// Reusable AE Interactive Cross-Promo Compose Component (zero external dependencies)
// Copy into your app's ui/components package and adjust the `package` declaration at line 1.
package fun.appengine.crosspromo

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.util.Locale
import java.util.concurrent.ConcurrentHashMap

data class AECrossPromoApp(
    val id: String,
    val androidPackage: String,
    val iconUrl: String,
    val accentColor: Long,
    val regions: List<String>,
    val priority: Int,
    val affinity: List<String>,
    val name: Map<String, String>,
    val tagline: Map<String, String>
)

data class AECrossPromoCatalog(
    val sectionTitle: Map<String, String>,
    val ctaLabel: Map<String, String>,
    val apps: List<AECrossPromoApp>
)

object AECrossPromoRepository {
    private const val ENDPOINT = "https://appengine.fun/api/crosspromo.json"
    private const val PREFS = "ae_crosspromo_cache_v1"
    private const val KEY_JSON = "json"
    private const val KEY_TS = "ts"
    private const val TTL_MS = 24L * 60L * 60L * 1000L

    private val iconCache = ConcurrentHashMap<String, Bitmap>()

    fun cachedOrFallback(context: Context): AECrossPromoCatalog {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val raw = prefs.getString(KEY_JSON, null)
        if (!raw.isNullOrBlank()) {
            parseCatalog(raw)?.let { return it }
        }
        return FALLBACK
    }

    suspend fun fetchIfStale(context: Context): AECrossPromoCatalog = withContext(Dispatchers.IO) {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val lastTs = prefs.getLong(KEY_TS, 0L)
        val cached = prefs.getString(KEY_JSON, null)
        if (!cached.isNullOrBlank() && (System.currentTimeMillis() - lastTs) < TTL_MS) {
            parseCatalog(cached)?.let { return@withContext it }
        }
        try {
            val conn = (URL(ENDPOINT).openConnection() as HttpURLConnection).apply {
                connectTimeout = 6_000
                readTimeout = 6_000
                requestMethod = "GET"
            }
            if (conn.responseCode in 200..299) {
                val body = conn.inputStream.bufferedReader().use { it.readText() }
                parseCatalog(body)?.let { parsed ->
                    prefs.edit()
                        .putString(KEY_JSON, body)
                        .putLong(KEY_TS, System.currentTimeMillis())
                        .apply()
                    return@withContext parsed
                }
            }
        } catch (_: Throwable) {
            // Silent offline fallback
        }
        cachedOrFallback(context)
    }

    suspend fun loadIcon(url: String): Bitmap? = withContext(Dispatchers.IO) {
        iconCache[url]?.let { return@withContext it }
        try {
            val conn = (URL(url).openConnection() as HttpURLConnection).apply {
                connectTimeout = 6_000
                readTimeout = 6_000
            }
            if (conn.responseCode in 200..299) {
                val bmp = conn.inputStream.use { BitmapFactory.decodeStream(it) }
                if (bmp != null) {
                    iconCache[url] = bmp
                    return@withContext bmp
                }
            }
        } catch (_: Throwable) {
            // Keep placeholder initial
        }
        null
    }

    fun filterRecommended(
        catalog: AECrossPromoCatalog,
        currentAppId: String,
        currentPackage: String,
        maxItems: Int = 4
    ): List<AECrossPromoApp> {
        val normId = currentAppId.lowercase(Locale.ROOT)
        val normPkg = currentPackage.lowercase(Locale.ROOT)
        val locale = Locale.getDefault()
        val country = locale.country.uppercase(Locale.ROOT)
        val isTaiwan = country == "TW" || (locale.language.equals("zh", true) && locale.script.equals("Hant", true))

        val eligible = catalog.apps.filter { app ->
            if (app.id.lowercase(Locale.ROOT) == normId) return@filter false
            if (app.androidPackage.lowercase(Locale.ROOT) == normPkg) return@filter false
            if (app.regions.contains("*")) return@filter true
            if (country.isNotEmpty() && app.regions.any { it.equals(country, true) }) return@filter true
            if (app.regions.any { it.equals("TW", true) } && isTaiwan) return@filter true
            false
        }

        return eligible.sortedWith(
            compareBy<AECrossPromoApp> { app ->
                val idx = app.affinity.indexOf(normId)
                if (idx >= 0) idx else Int.MAX_VALUE
            }.thenByDescending { it.priority }
        ).take(maxItems)
    }

    fun resolveLang(override: String? = null): String {
        val raw = (override ?: Locale.getDefault().toLanguageTag()).lowercase(Locale.ROOT)
        return when {
            raw.contains("zh-hant") || raw.contains("zh-tw") || raw.contains("zh-hk") || raw.contains("zh-mo") -> "zh-Hant"
            raw.startsWith("zh") -> "zh-Hans"
            raw.startsWith("ja") -> "ja"
            raw.startsWith("ko") -> "ko"
            raw.startsWith("es") -> "es"
            else -> "en"
        }
    }

    fun openPlayStore(context: Context, targetPackage: String, sourceAppId: String) {
        val ref = URLEncoder.encode("utm_source=$sourceAppId&utm_medium=crosspromo", "UTF-8")
        val marketIntent = Intent(
            Intent.ACTION_VIEW,
            Uri.parse("market://details?id=$targetPackage&referrer=$ref")
        ).apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        val webIntent = Intent(
            Intent.ACTION_VIEW,
            Uri.parse("https://play.google.com/store/apps/details?id=$targetPackage&referrer=$ref")
        ).apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        try {
            context.startActivity(marketIntent)
        } catch (_: Throwable) {
            try {
                context.startActivity(webIntent)
            } catch (_: Throwable) {
                // Ignore if no browser installed
            }
        }
    }

    private fun parseCatalog(raw: String): AECrossPromoCatalog? = try {
        val root = JSONObject(raw)
        val sectionTitle = root.optJSONObject("sectionTitle").toStringMap()
        val ctaLabel = root.optJSONObject("ctaLabel").toStringMap()
        val arr = root.optJSONArray("apps") ?: return null
        val list = buildList {
            for (i in 0 until arr.length()) {
                val o = arr.getJSONObject(i)
                val regionsArr = o.optJSONArray("regions")
                val regions = buildList {
                    if (regionsArr != null) {
                        for (j in 0 until regionsArr.length()) add(regionsArr.getString(j))
                    }
                }
                val affArr = o.optJSONArray("affinity")
                val affinity = buildList {
                    if (affArr != null) {
                        for (j in 0 until affArr.length()) add(affArr.getString(j).lowercase(Locale.ROOT))
                    }
                }
                val hex = o.optString("accentHex", "#38BDF8").removePrefix("#")
                val colorLong = (0xFF000000L or (hex.toLongOrNull(16) ?: 0x38BDF8L))
                add(
                    AECrossPromoApp(
                        id = o.getString("id"),
                        androidPackage = o.getString("androidPackage"),
                        iconUrl = o.getString("iconUrl"),
                        accentColor = colorLong,
                        regions = regions.ifEmpty { listOf("*") },
                        priority = o.optInt("priority", 50),
                        affinity = affinity,
                        name = o.optJSONObject("name").toStringMap(),
                        tagline = o.optJSONObject("tagline").toStringMap()
                    )
                )
            }
        }
        AECrossPromoCatalog(sectionTitle = sectionTitle, ctaLabel = ctaLabel, apps = list)
    } catch (_: Throwable) {
        null
    }

    private fun JSONObject?.toStringMap(): Map<String, String> {
        if (this == null) return emptyMap()
        val map = LinkedHashMap<String, String>()
        val keys = keys()
        while (keys.hasNext()) {
            val k = keys.next()
            map[k] = optString(k, "")
        }
        return map
    }

    private val FALLBACK = AECrossPromoCatalog(
        sectionTitle = mapOf(
            "en" to "More Apps by AE Interactive",
            "zh-Hant" to "AE Interactive 更多作品",
            "zh-Hans" to "AE Interactive 更多作品",
            "ja" to "AE Interactive のアプリ",
            "ko" to "AE Interactive 다른 앱",
            "es" to "Más apps de AE Interactive"
        ),
        ctaLabel = mapOf(
            "en" to "Get",
            "zh-Hant" to "免費下載",
            "zh-Hans" to "免费下载",
            "ja" to "入手",
            "ko" to "받기",
            "es" to "Obtener"
        ),
        apps = listOf(
            AECrossPromoApp(
                id = "stilltide", androidPackage = "fun.appengine.stilltide",
                iconUrl = "https://appengine.fun/images/icon_stilltide.webp",
                accentColor = 0xFF82C6FCL, regions = listOf("*"), priority = 100,
                affinity = listOf("workouttimer", "roadshield", "nihongo", "englishgo", "koreango", "espanolgo", "mandaringo"),
                name = mapOf("en" to "Stilltide", "zh-Hant" to "靜潮 Stilltide", "zh-Hans" to "静潮 Stilltide", "ja" to "Stilltide", "ko" to "Stilltide", "es" to "Stilltide"),
                tagline = mapOf(
                    "en" to "Sleep & Calm Audio · 438 sessions + white noise",
                    "zh-Hant" to "三語深眠引導與立體聲自然白噪音",
                    "zh-Hans" to "三语深眠引导与立体声自然白噪音",
                    "ja" to "睡眠・リラックス音声＆自然ホワイトノイズ",
                    "ko" to "수면 오디오 438편 & 자연 백색소음",
                    "es" to "Sueño profundo, calma y ruido blanco estéreo"
                )
            ),
            AECrossPromoApp(
                id = "workouttimer", androidPackage = "fun.appengine.workouttimer",
                iconUrl = "https://appengine.fun/images/icon_workouttimer.webp",
                accentColor = 0xFF30D158L, regions = listOf("*"), priority = 95,
                affinity = listOf("stilltide", "roadshield", "nihongo", "englishgo", "koreango", "espanolgo", "mandaringo"),
                name = mapOf("en" to "Workout Timer", "zh-Hant" to "Workout Timer 健身計時", "zh-Hans" to "Workout Timer 健身计时", "ja" to "Workout Timer", "ko" to "Workout Timer", "es" to "Workout Timer"),
                tagline = mapOf(
                    "en" to "Zero-ad HIIT & Tabata with 7 HD video coaches",
                    "zh-Hant" to "零廣告 HIIT / Tabata 真人語音與影片帶練",
                    "zh-Hans" to "零广告 HIIT / Tabata 真人语音与视频跟练",
                    "ja" to "広告ゼロ HIIT・Tabata 音声コーチタイマー",
                    "ko" to "무광고 HIIT · 타바타 보이스 코치 타이머",
                    "es" to "HIIT y Tabata sin anuncios con 7 coaches HD"
                )
            ),
            AECrossPromoApp(
                id = "roadshield", androidPackage = "fun.appengine.roadshield",
                iconUrl = "https://appengine.fun/images/icon_roadshield.webp",
                accentColor = 0xFFF59E0BL, regions = listOf("TW"), priority = 92,
                affinity = listOf("workouttimer", "stilltide", "nihongo", "englishgo", "koreango"),
                name = mapOf("en" to "RoadShield Taiwan", "zh-Hant" to "路盾測速 RoadShield", "zh-Hans" to "路盾测速 RoadShield", "ja" to "路盾測速 (台湾)", "ko" to "RoadShield 대만", "es" to "RoadShield Taiwán"),
                tagline = mapOf(
                    "en" to "Taiwan speed camera & average-speed voice alerts",
                    "zh-Hant" to "台灣國台語真人測速照相・區間測速・科技執法",
                    "zh-Hans" to "台湾国台语真人测速照相・区间测速提醒",
                    "ja" to "台湾全土の速度取締り＆区間速度アラート",
                    "ko" to "대만 전역 과속·구간 단속 카메라 음성 알림",
                    "es" to "Alertas GPS de radares y tramo en Taiwán"
                )
            ),
            AECrossPromoApp(
                id = "nihongo", androidPackage = "fun.appengine.nihongo",
                iconUrl = "https://appengine.fun/images/icon_nihongo.webp",
                accentColor = 0xFF818CF8L, regions = listOf("*"), priority = 88,
                affinity = listOf("koreango", "englishgo", "espanolgo", "mandaringo", "roadshield", "workouttimer"),
                name = mapOf("en" to "NihonGo", "zh-Hant" to "NihonGo 旅遊日語", "zh-Hans" to "NihonGo 旅游日语", "ja" to "NihonGo", "ko" to "NihonGo 여행 일본어", "es" to "NihonGo Japonés"),
                tagline = mapOf(
                    "en" to "Travel Japanese · 104 Kana & 100 real videos",
                    "zh-Hant" to "旅日會話、五十音筆順與 100 實境短片",
                    "zh-Hans" to "旅日会话、五十音笔顺与 100 实景短片",
                    "ja" to "旅行日本語・104かな＆100実境動画",
                    "ko" to "여행 일본어 · 104 가나 & 100 실전 영상",
                    "es" to "Japonés de viaje · 104 Kana y 100 vídeos"
                )
            ),
            AECrossPromoApp(
                id = "englishgo", androidPackage = "fun.appengine.englishgo",
                iconUrl = "https://appengine.fun/images/icon_englishgo.webp",
                accentColor = 0xFF38BDF8L, regions = listOf("*"), priority = 85,
                affinity = listOf("nihongo", "koreango", "espanolgo", "mandaringo", "roadshield", "workouttimer"),
                name = mapOf("en" to "EnglishGo", "zh-Hant" to "EnglishGo 旅遊英語", "zh-Hans" to "EnglishGo 旅游英语", "ja" to "EnglishGo 旅行英語", "ko" to "EnglishGo 여행 영어", "es" to "EnglishGo Inglés"),
                tagline = mapOf(
                    "en" to "Travel English · 44 US/UK IPA & 100 videos",
                    "zh-Hant" to "旅遊英語、44 美英音標與雙向即時口譯",
                    "zh-Hans" to "旅游英语、44 美语音标与双向实时翻译",
                    "ja" to "旅行英語・米英44 IPA＆100実境動画",
                    "ko" to "여행 영어 · 44 US/UK IPA & 100 영상",
                    "es" to "Inglés de viaje · 44 IPA US/UK y 100 vídeos"
                )
            ),
            AECrossPromoApp(
                id = "koreango", androidPackage = "fun.appengine.koreango",
                iconUrl = "https://appengine.fun/images/icon_koreango.webp",
                accentColor = 0xFF2DD4BFL, regions = listOf("*"), priority = 82,
                affinity = listOf("nihongo", "englishgo", "espanolgo", "mandaringo", "roadshield"),
                name = mapOf("en" to "KoreanGo", "zh-Hant" to "KoreanGo 旅遊韓語", "zh-Hans" to "KoreanGo 旅游韩语", "ja" to "KoreanGo 旅行韓国語", "ko" to "KoreanGo", "es" to "KoreanGo Coreano"),
                tagline = mapOf(
                    "en" to "Travel Korean · 40 Hangul & 100 Seoul videos",
                    "zh-Hant" to "旅遊韓語、四十音手寫與 100 首爾短片",
                    "zh-Hans" to "旅游韩语、四十音手写与 100 首尔短片",
                    "ja" to "旅行韓国語・40ハングル＆100ソウル動画",
                    "ko" to "여행 한국어 · 한글 40자 & 100 영상",
                    "es" to "Coreano de viaje · 40 Hangul y 100 vídeos"
                )
            )
        )
    )
}

@Composable
fun AECrossPromoSection(
    currentAppId: String,
    cardBg: Color,
    titleColor: Color = MaterialTheme.colorScheme.onSurface,
    subtitleColor: Color = MaterialTheme.colorScheme.onSurfaceVariant,
    dividerColor: Color = MaterialTheme.colorScheme.outline.copy(alpha = 0.25f),
    borderColor: Color? = null,
    languageOverride: String? = null,
    maxItems: Int = 4,
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current
    var catalog by remember { mutableStateOf(AECrossPromoRepository.cachedOrFallback(context)) }

    LaunchedEffect(Unit) {
        catalog = AECrossPromoRepository.fetchIfStale(context)
    }

    val lang = remember(languageOverride) { AECrossPromoRepository.resolveLang(languageOverride) }
    val apps = remember(catalog, currentAppId, maxItems) {
        AECrossPromoRepository.filterRecommended(
            catalog = catalog,
            currentAppId = currentAppId,
            currentPackage = context.packageName,
            maxItems = maxItems
        )
    }

    if (apps.isEmpty()) return

    val headerText = catalog.sectionTitle[lang] ?: catalog.sectionTitle["en"] ?: "More Apps by AE Interactive"
    val ctaText = catalog.ctaLabel[lang] ?: catalog.ctaLabel["en"] ?: "Get"

    Column(modifier = modifier.fillMaxWidth()) {
        Text(
            text = headerText,
            fontSize = 13.sp,
            fontWeight = FontWeight.SemiBold,
            color = subtitleColor,
            modifier = Modifier.padding(horizontal = 4.dp, vertical = 4.dp)
        )
        Spacer(modifier = Modifier.height(4.dp))
        Card(
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = cardBg),
            modifier = Modifier
                .fillMaxWidth()
                .then(
                    if (borderColor != null) Modifier.border(1.dp, borderColor, RoundedCornerShape(16.dp))
                    else Modifier
                )
        ) {
            Column(modifier = Modifier.fillMaxWidth()) {
                apps.forEachIndexed { idx, app ->
                    val appName = app.name[lang] ?: app.name["en"] ?: app.id
                    val appTagline = app.tagline[lang] ?: app.tagline["en"] ?: ""
                    val accent = Color(app.accentColor)
                    var bitmap by remember(app.iconUrl) { mutableStateOf<Bitmap?>(null) }

                    LaunchedEffect(app.iconUrl) {
                        bitmap = AECrossPromoRepository.loadIcon(app.iconUrl)
                    }

                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable {
                                AECrossPromoRepository.openPlayStore(
                                    context = context,
                                    targetPackage = app.androidPackage,
                                    sourceAppId = currentAppId
                                )
                            }
                            .padding(horizontal = 14.dp, vertical = 12.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Box(
                            modifier = Modifier
                                .size(42.dp)
                                .clip(RoundedCornerShape(10.dp))
                                .background(accent.copy(alpha = 0.18f))
                                .border(0.6.dp, dividerColor, RoundedCornerShape(10.dp)),
                            contentAlignment = Alignment.Center
                        ) {
                            val loaded = bitmap
                            if (loaded != null) {
                                Image(
                                    bitmap = loaded.asImageBitmap(),
                                    contentDescription = appName,
                                    contentScale = ContentScale.Crop,
                                    modifier = Modifier.size(42.dp)
                                )
                            } else {
                                Text(
                                    text = appName.take(1).uppercase(Locale.ROOT),
                                    fontSize = 16.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = accent
                                )
                            }
                        }

                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = appName,
                                fontSize = 14.5.sp,
                                fontWeight = FontWeight.SemiBold,
                                color = titleColor,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                            Text(
                                text = appTagline,
                                fontSize = 12.sp,
                                lineHeight = 16.sp,
                                color = subtitleColor,
                                maxLines = 2,
                                overflow = TextOverflow.Ellipsis
                            )
                        }

                        Surface(
                            shape = RoundedCornerShape(99.dp),
                            color = accent.copy(alpha = 0.16f)
                        ) {
                            Text(
                                text = ctaText,
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Bold,
                                color = accent,
                                modifier = Modifier.padding(horizontal = 11.dp, vertical = 5.dp)
                            )
                        }
                    }

                    if (idx < apps.lastIndex) {
                        HorizontalDivider(
                            modifier = Modifier.padding(horizontal = 14.dp),
                            color = dividerColor,
                            thickness = 0.5.dp
                        )
                    }
                }
            }
        }
    }
}
