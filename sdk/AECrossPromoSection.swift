import SwiftUI
#if canImport(StoreKit) && canImport(UIKit)
import StoreKit
import UIKit
#endif

// MARK: - Models

public struct AECrossPromoCatalog: Codable, Sendable {
    public let schemaVersion: Int
    public let updatedAt: String
    public let sectionTitle: [String: String]
    public let ctaLabel: [String: String]
    public let apps: [AECrossPromoApp]
}

public struct AECrossPromoApp: Codable, Identifiable, Sendable, Hashable {
    public let id: String
    public let category: String
    public let iosAppId: String
    public let iosBundleId: String
    public let androidPackage: String
    public let iconUrl: String
    public let websiteUrl: String
    public let accentHex: String
    public let regions: [String]
    public let priority: Int
    public let affinity: [String]?
    public let name: [String: String]
    public let tagline: [String: String]
}

// MARK: - Store & Offline Fallback

@MainActor
public final class AECrossPromoStore: ObservableObject {
    public static let shared = AECrossPromoStore()

    @Published public private(set) var catalog: AECrossPromoCatalog

    private let endpoint = URL(string: "https://appengine.fun/api/crosspromo.json")!
    private let cacheDataKey = "ae_crosspromo_cache_json_v1"
    private let cacheDateKey = "ae_crosspromo_cache_date_v1"
    private let cacheTTL: TimeInterval = 24 * 60 * 60
    private var hasTriggeredFetch = false

    private init() {
        if let data = UserDefaults.standard.data(forKey: cacheDataKey),
           let decoded = try? JSONDecoder().decode(AECrossPromoCatalog.self, from: data) {
            self.catalog = decoded
        } else {
            self.catalog = Self.bundledFallback
        }
    }

    public func refreshIfNeeded() {
        guard !hasTriggeredFetch else { return }
        hasTriggeredFetch = true

        if let last = UserDefaults.standard.object(forKey: cacheDateKey) as? Date,
           Date().timeIntervalSince(last) < cacheTTL,
           UserDefaults.standard.data(forKey: cacheDataKey) != nil {
            return
        }

        Task {
            do {
                var req = URLRequest(url: endpoint)
                req.timeoutInterval = 8
                req.cachePolicy = .reloadIgnoringLocalCacheData
                let (data, resp) = try await URLSession.shared.data(for: req)
                guard let http = resp as? HTTPURLResponse, (200..<300).contains(http.statusCode) else { return }
                let decoded = try JSONDecoder().decode(AECrossPromoCatalog.self, from: data)
                self.catalog = decoded
                UserDefaults.standard.set(data, forKey: cacheDataKey)
                UserDefaults.standard.set(Date(), forKey: cacheDateKey)
            } catch {
                // Silent offline fallback
            }
        }
    }

    public func recommendedApps(
        currentAppId: String,
        maxItems: Int = 4,
        regionCode: String? = Locale.current.region?.identifier
    ) -> [AECrossPromoApp] {
        let currentBundle = Bundle.main.bundleIdentifier?.lowercased() ?? ""
        let normId = currentAppId.lowercased()
        let region = (regionCode ?? "").uppercased()
        let isTaiwanUser = region == "TW" || Locale.preferredLanguages.first?.lowercased().contains("zh-hant") == true

        let eligible = catalog.apps.filter { app in
            if app.id.lowercased() == normId { return false }
            if !currentBundle.isEmpty && app.iosBundleId.lowercased() == currentBundle { return false }
            if app.regions.contains("*") { return true }
            if !region.isEmpty && app.regions.map({ $0.uppercased() }).contains(region) { return true }
            if app.regions.map({ $0.uppercased() }).contains("TW") && isTaiwanUser { return true }
            return false
        }

        let sorted = eligible.sorted { lhs, rhs in
            let lAffinity = lhs.affinity?.firstIndex(of: normId)
            let rAffinity = rhs.affinity?.firstIndex(of: normId)
            switch (lAffinity, rAffinity) {
            case let (l?, r?):
                if l != r { return l < r }
            case (.some, .none):
                return true
            case (.none, .some):
                return false
            case (.none, .none):
                break
            }
            return lhs.priority > rhs.priority
        }

        return Array(sorted.prefix(maxItems))
    }

    public static func resolvedLanguageCode(override: String? = nil) -> String {
        let raw = (override ?? Locale.preferredLanguages.first ?? "en").lowercased()
        if raw.contains("zh-hant") || raw.contains("zh-tw") || raw.contains("zh-hk") || raw.contains("zh-mo") {
            return "zh-Hant"
        }
        if raw.hasPrefix("zh") { return "zh-Hans" }
        if raw.hasPrefix("ja") { return "ja" }
        if raw.hasPrefix("ko") { return "ko" }
        if raw.hasPrefix("es") { return "es" }
        return "en"
    }

    public func localizedText(_ map: [String: String], lang: String) -> String {
        map[lang] ?? map["en"] ?? map.values.first ?? ""
    }

    private static let bundledFallback = AECrossPromoCatalog(
        schemaVersion: 1,
        updatedAt: "2026-12-26",
        sectionTitle: [
            "en": "More Apps by AE Interactive",
            "zh-Hant": "AE Interactive 更多作品",
            "zh-Hans": "AE Interactive 更多作品",
            "ja": "AE Interactive のアプリ",
            "ko": "AE Interactive 다른 앱",
            "es": "Más apps de AE Interactive"
        ],
        ctaLabel: [
            "en": "Get",
            "zh-Hant": "免費下載",
            "zh-Hans": "免费下载",
            "ja": "入手",
            "ko": "받기",
            "es": "Obtener"
        ],
        apps: [
            AECrossPromoApp(
                id: "stilltide", category: "wellness",
                iosAppId: "6849401079", iosBundleId: "com.chiangkevin.stilltide",
                androidPackage: "fun.appengine.stilltide",
                iconUrl: "https://appengine.fun/images/icon_stilltide.webp",
                websiteUrl: "https://stilltide.appengine.fun",
                accentHex: "#82C6FC", regions: ["*"], priority: 100,
                affinity: ["workouttimer", "roadshield", "nihongo", "englishgo", "koreango", "espanolgo", "mandaringo"],
                name: ["en": "Stilltide", "zh-Hant": "靜潮 Stilltide", "zh-Hans": "静潮 Stilltide", "ja": "Stilltide", "ko": "Stilltide", "es": "Stilltide"],
                tagline: [
                    "en": "Sleep & Calm Audio · 438 sessions + white noise",
                    "zh-Hant": "三語深眠引導與立體聲自然白噪音",
                    "zh-Hans": "三语深眠引导与立体声自然白噪音",
                    "ja": "睡眠・リラックス音声＆自然ホワイトノイズ",
                    "ko": "수면 오디오 438편 & 자연 백색소음",
                    "es": "Sueño profundo, calma y ruido blanco estéreo"
                ]
            ),
            AECrossPromoApp(
                id: "workouttimer", category: "fitness",
                iosAppId: "6811742209", iosBundleId: "com.chiangkevin.workouttimer",
                androidPackage: "fun.appengine.workouttimer",
                iconUrl: "https://appengine.fun/images/icon_workouttimer.webp",
                websiteUrl: "https://workout.appengine.fun",
                accentHex: "#30D158", regions: ["*"], priority: 95,
                affinity: ["stilltide", "roadshield", "nihongo", "englishgo", "koreango", "espanolgo", "mandaringo"],
                name: ["en": "Workout Timer", "zh-Hant": "Workout Timer 健身計時", "zh-Hans": "Workout Timer 健身计时", "ja": "Workout Timer", "ko": "Workout Timer", "es": "Workout Timer"],
                tagline: [
                    "en": "Zero-ad HIIT & Tabata with 7 HD video coaches",
                    "zh-Hant": "零廣告 HIIT / Tabata 真人語音與影片帶練",
                    "zh-Hans": "零广告 HIIT / Tabata 真人语音与视频跟练",
                    "ja": "広告ゼロ HIIT・Tabata 音声コーチタイマー",
                    "ko": "무광고 HIIT · 타바타 보이스 코치 타이머",
                    "es": "HIIT y Tabata sin anuncios con 7 coaches HD"
                ]
            ),
            AECrossPromoApp(
                id: "roadshield", category: "drive",
                iosAppId: "6847914814", iosBundleId: "com.chiangkevin.roadshield",
                androidPackage: "fun.appengine.roadshield",
                iconUrl: "https://appengine.fun/images/icon_roadshield.webp",
                websiteUrl: "https://roadshield.appengine.fun",
                accentHex: "#F59E0B", regions: ["TW"], priority: 92,
                affinity: ["workouttimer", "stilltide", "nihongo", "englishgo", "koreango"],
                name: ["en": "RoadShield Taiwan", "zh-Hant": "路盾測速 RoadShield", "zh-Hans": "路盾测速 RoadShield", "ja": "路盾測速 (台湾)", "ko": "RoadShield 대만", "es": "RoadShield Taiwán"],
                tagline: [
                    "en": "Taiwan speed camera & average-speed voice alerts",
                    "zh-Hant": "台灣國台語真人測速照相・區間測速・科技執法",
                    "zh-Hans": "台湾国台语真人测速照相・区间测速提醒",
                    "ja": "台湾全土の速度取締り＆区間速度アラート",
                    "ko": "대만 전역 과속·구간 단속 카메라 음성 알림",
                    "es": "Alertas GPS de radares y tramo en Taiwán"
                ]
            ),
            AECrossPromoApp(
                id: "nihongo", category: "language",
                iosAppId: "6836279889", iosBundleId: "com.chiangkevin.kanamaster",
                androidPackage: "fun.appengine.nihongo",
                iconUrl: "https://appengine.fun/images/icon_nihongo.webp",
                websiteUrl: "https://nihongo.appengine.fun",
                accentHex: "#818CF8", regions: ["*"], priority: 88,
                affinity: ["koreango", "englishgo", "espanolgo", "mandaringo", "roadshield", "workouttimer"],
                name: ["en": "NihonGo", "zh-Hant": "NihonGo 旅遊日語", "zh-Hans": "NihonGo 旅游日语", "ja": "NihonGo", "ko": "NihonGo 여행 일본어", "es": "NihonGo Japonés"],
                tagline: [
                    "en": "Travel Japanese · 104 Kana & 100 real videos",
                    "zh-Hant": "旅日會話、五十音筆順與 100 實境短片",
                    "zh-Hans": "旅日会话、五十音笔顺与 100 实景短片",
                    "ja": "旅行日本語・104かな＆100実境動画",
                    "ko": "여행 일본어 · 104 가나 & 100 실전 영상",
                    "es": "Japonés de viaje · 104 Kana y 100 vídeos"
                ]
            ),
            AECrossPromoApp(
                id: "englishgo", category: "language",
                iosAppId: "6837609680", iosBundleId: "com.chiangkevin.englishgo",
                androidPackage: "fun.appengine.englishgo",
                iconUrl: "https://appengine.fun/images/icon_englishgo.webp",
                websiteUrl: "https://englishgo.appengine.fun",
                accentHex: "#38BDF8", regions: ["*"], priority: 85,
                affinity: ["nihongo", "koreango", "espanolgo", "mandaringo", "roadshield", "workouttimer"],
                name: ["en": "EnglishGo", "zh-Hant": "EnglishGo 旅遊英語", "zh-Hans": "EnglishGo 旅游英语", "ja": "EnglishGo 旅行英語", "ko": "EnglishGo 여행 영어", "es": "EnglishGo Inglés"],
                tagline: [
                    "en": "Travel English · 44 US/UK IPA & 100 videos",
                    "zh-Hant": "旅遊英語、44 美英音標與雙向即時口譯",
                    "zh-Hans": "旅游英语、44 美语音标与双向实时翻译",
                    "ja": "旅行英語・米英44 IPA＆100実境動画",
                    "ko": "여행 영어 · 44 US/UK IPA & 100 영상",
                    "es": "Inglés de viaje · 44 IPA US/UK y 100 vídeos"
                ]
            ),
            AECrossPromoApp(
                id: "koreango", category: "language",
                iosAppId: "6838241626", iosBundleId: "com.chiangkevin.koreango",
                androidPackage: "fun.appengine.koreango",
                iconUrl: "https://appengine.fun/images/icon_koreango.webp",
                websiteUrl: "https://koreango.appengine.fun",
                accentHex: "#2DD4BF", regions: ["*"], priority: 82,
                affinity: ["nihongo", "englishgo", "espanolgo", "mandaringo", "roadshield"],
                name: ["en": "KoreanGo", "zh-Hant": "KoreanGo 旅遊韓語", "zh-Hans": "KoreanGo 旅游韩语", "ja": "KoreanGo 旅行韓国語", "ko": "KoreanGo", "es": "KoreanGo Coreano"],
                tagline: [
                    "en": "Travel Korean · 40 Hangul & 100 Seoul videos",
                    "zh-Hant": "旅遊韓語、四十音手寫與 100 首爾短片",
                    "zh-Hans": "旅游韩语、四十音手写与 100 首尔短片",
                    "ja": "旅行韓国語・40ハングル＆100ソウル動画",
                    "ko": "여행 한국어 · 한글 40자 & 100 영상",
                    "es": "Coreano de viaje · 40 Hangul y 100 vídeos"
                ]
            )
        ]
    )
}

// MARK: - In-App StoreKit Product Sheet Presenter (iOS)

#if canImport(StoreKit) && canImport(UIKit) && !os(tvOS)
@MainActor
private final class AEStoreSheetPresenter: NSObject, SKStoreProductViewControllerDelegate {
    static let shared = AEStoreSheetPresenter()
    private var isPresenting = false

    func present(appId: String, sourceAppId: String) {
        guard let numericId = Int(appId) else {
            openFallbackURL(appId: appId, sourceAppId: sourceAppId)
            return
        }
        guard !isPresenting, let topVC = Self.topViewController() else {
            openFallbackURL(appId: appId, sourceAppId: sourceAppId)
            return
        }

        isPresenting = true
        let storeVC = SKStoreProductViewController()
        storeVC.delegate = self
        let params: [String: Any] = [
            SKStoreProductParameterITunesItemIdentifier: NSNumber(value: numericId),
            SKStoreProductParameterCampaignToken: "crosspromo_\(sourceAppId)"
        ]
        topVC.present(storeVC, animated: true)
        storeVC.loadProduct(withParameters: params) { [weak self] ok, _ in
            if !ok {
                DispatchQueue.main.async {
                    storeVC.dismiss(animated: true) {
                        self?.isPresenting = false
                        self?.openFallbackURL(appId: appId, sourceAppId: sourceAppId)
                    }
                }
            }
        }
    }

    nonisolated func productViewControllerDidFinish(_ viewController: SKStoreProductViewController) {
        Task { @MainActor in
            viewController.dismiss(animated: true) {
                self.isPresenting = false
            }
        }
    }

    private func openFallbackURL(appId: String, sourceAppId: String) {
        let str = "https://apps.apple.com/app/id\(appId)?ct=crosspromo_\(sourceAppId)&mt=8"
        if let url = URL(string: str) {
            UIApplication.shared.open(url)
        }
    }

    private static func topViewController() -> UIViewController? {
        let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        let root = scenes.first(where: { $0.activationState == .foregroundActive })?.windows.first(where: { $0.isKeyWindow })?.rootViewController
            ?? scenes.first?.windows.first?.rootViewController
        var current = root
        while let presented = current?.presentedViewController {
            current = presented
        }
        return current
    }
}
#endif

// MARK: - SwiftUI Settings Section

public struct AECrossPromoSection: View {
    public let currentAppId: String
    public var maxItems: Int
    public var languageOverride: String?
    public var darkCardStyle: Bool

    @StateObject private var store = AECrossPromoStore.shared

    public init(
        currentAppId: String,
        maxItems: Int = 4,
        languageOverride: String? = nil,
        darkCardStyle: Bool = false
    ) {
        self.currentAppId = currentAppId
        self.maxItems = maxItems
        self.languageOverride = languageOverride
        self.darkCardStyle = darkCardStyle
    }

    public var body: some View {
        let lang = AECrossPromoStore.resolvedLanguageCode(override: languageOverride)
        let apps = store.recommendedApps(currentAppId: currentAppId, maxItems: maxItems)

        if !apps.isEmpty {
            Section {
                ForEach(apps) { app in
                    Button {
                        openStore(app: app)
                    } label: {
                        HStack(spacing: 12) {
                            AsyncImage(url: URL(string: app.iconUrl)) { phase in
                                switch phase {
                                case .success(let img):
                                    img
                                        .resizable()
                                        .aspectRatio(contentMode: .fill)
                                default:
                                    RoundedRectangle(cornerRadius: 10, style: .continuous)
                                        .fill(Color(aeHex: app.accentHex).opacity(0.22))
                                        .overlay(
                                            Text(String(store.localizedText(app.name, lang: lang).prefix(1)))
                                                .font(.headline.weight(.bold))
                                                .foregroundStyle(Color(aeHex: app.accentHex))
                                        )
                                }
                            }
                            .frame(width: 42, height: 42)
                            .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                            .overlay(
                                RoundedRectangle(cornerRadius: 10, style: .continuous)
                                    .stroke(Color.primary.opacity(0.12), lineWidth: 0.6)
                            )

                            VStack(alignment: .leading, spacing: 2) {
                                Text(store.localizedText(app.name, lang: lang))
                                    .font(.subheadline.weight(.semibold))
                                    .foregroundStyle(darkCardStyle ? Color.white : Color.primary)
                                    .lineLimit(1)
                                Text(store.localizedText(app.tagline, lang: lang))
                                    .font(.caption)
                                    .foregroundStyle(darkCardStyle ? Color.gray : Color.secondary)
                                    .lineLimit(2)
                            }

                            Spacer(minLength: 6)

                            Text(store.localizedText(store.catalog.ctaLabel, lang: lang))
                                .font(.caption.weight(.bold))
                                .foregroundStyle(Color(aeHex: app.accentHex))
                                .padding(.horizontal, 11)
                                .padding(.vertical, 5)
                                .background(
                                    Capsule()
                                        .fill(Color(aeHex: app.accentHex).opacity(0.15))
                                )
                        }
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                }
            } header: {
                Text(store.localizedText(store.catalog.sectionTitle, lang: lang))
                    .foregroundStyle(darkCardStyle ? Color.gray : Color.secondary)
            }
            .onAppear {
                store.refreshIfNeeded()
            }
        }
    }

    private func openStore(app: AECrossPromoApp) {
        #if canImport(StoreKit) && canImport(UIKit) && !os(tvOS)
        AEStoreSheetPresenter.shared.present(appId: app.iosAppId, sourceAppId: currentAppId)
        #else
        if let url = URL(string: "https://apps.apple.com/app/id\(app.iosAppId)?ct=crosspromo_\(currentAppId)&mt=8") {
            #if canImport(UIKit)
            UIApplication.shared.open(url)
            #endif
        }
        #endif
    }
}

private extension Color {
    init(aeHex: String) {
        let hex = aeHex.trimmingCharacters(in: CharacterSet.alphanumerics.inverted)
        var int: UInt64 = 0
        Scanner(string: hex).scanHexInt64(&int)
        let r = Double((int >> 16) & 0xFF) / 255.0
        let g = Double((int >> 8) & 0xFF) / 255.0
        let b = Double(int & 0xFF) / 255.0
        self.init(red: r, green: g, blue: b)
    }
}
