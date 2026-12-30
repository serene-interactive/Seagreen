import Foundation

public struct GridSource: Codable, Sendable {
    public let label: String
    public let detail: String
    public let url: String
}

public struct GridRegion: Codable, Identifiable, Sendable, Hashable {
    public let id: String
    public let name: String
    public let code: String
    public let gco2Kwh: Double
    public let year: Int?
    public let source: String
    public let group: String

    enum CodingKeys: String, CodingKey {
        case id, name, code, gco2Kwh = "gco2_kwh", year, source, group
    }
}

public struct GridCatalog: Sendable {
    public let sources: [String: GridSource]
    public let regions: [GridRegion]
    private let byID: [String: GridRegion]

    public init(sources: [String: GridSource], regions: [GridRegion]) {
        self.sources = sources
        self.regions = regions
        self.byID = Dictionary(uniqueKeysWithValues: regions.map { ($0.id, $0) })
    }

    public static func load(url: URL) throws -> GridCatalog {
        let data = try Data(contentsOf: url)
        let root = try JSONDecoder().decode(Root.self, from: data)
        return GridCatalog(sources: root.sources, regions: root.regions)
    }

    public static var fallback: GridCatalog {
        let world = GridRegion(id: "world", name: "World", code: "OWID_WRL", gco2Kwh: 458.3, year: 2025, source: "owid-ember", group: "world")
        return GridCatalog(sources: [:], regions: [world])
    }

    public func region(_ id: String) -> GridRegion {
        byID[id] ?? byID["world"] ?? regions[0]
    }

    public func regionName(_ id: String) -> String { region(id).name }
    public func source(_ id: String) -> GridSource? { sources[region(id).source] }

    public var pickerRegions: [GridRegion] {
        regions.sorted {
            let a = $0.group == "world" ? 1 : 0
            let b = $1.group == "world" ? 1 : 0
            if a != b { return a < b }
            return $0.name.localizedCaseInsensitiveCompare($1.name) == .orderedAscending
        }
    }

    /// Local-only default: locale region when we have it, otherwise the world average.
    public func detectedRegionID(locale: Locale = .current, timeZone: TimeZone = .current) -> String {
        if let code = locale.region?.identifier.uppercased() {
            if let match = regions.first(where: { $0.code.uppercased() == code }) { return match.id }
            if code == "US" { return "usa" }
        }
        if timeZone.identifier.hasPrefix("America/") { return "usa" }
        if timeZone.identifier.hasPrefix("Europe/London") { return "gbr" }
        return "world"
    }

    private struct Root: Codable { let sources: [String: GridSource]; let regions: [GridRegion] }
}

public struct CarbonEquivalent: Identifiable, Sendable {
    public let id: String
    public let label: String
    public let value: Double
    public let unit: String
    public let note: String
}

public enum CarbonMath {
    public static func grams(energyWh: Double, intensityGPerKWh: Double) -> Double {
        guard energyWh.isFinite, intensityGPerKWh.isFinite else { return 0 }
        return max(0, energyWh / 1000 * intensityGPerKWh)
    }

    /// Illustrative comparisons; constants mirror the Python dashboard's assumptions.
    public static func equivalents(energyWh: Double, grams: Double) -> [CarbonEquivalent] {
        let wh = max(0, energyWh.isFinite ? energyWh : 0)
        let g = max(0, grams.isFinite ? grams : 0)
        return [
            CarbonEquivalent(id: "phone", label: "Smartphone charges", value: wh / 12.0, unit: "charges", note: "Assumes 12 Wh per full charge."),
            CarbonEquivalent(id: "led", label: "LED bulb hours", value: wh / 10.0, unit: "hours", note: "Assumes a 10 W LED bulb."),
            CarbonEquivalent(id: "search", label: "Google searches", value: wh / 0.3, unit: "searches", note: "Assumes 0.3 Wh per search (Google disclosure)."),
            CarbonEquivalent(id: "car", label: "Miles in a gas car", value: g / 404.0, unit: "miles", note: "Assumes 404 g CO₂e per mile (U.S. EPA: 8.887 kg/gal ÷ 22 mpg)."),
            CarbonEquivalent(id: "tree", label: "Tree-days", value: g / 59.7, unit: "days", note: "Assumes one mature tree absorbs ~21.8 kg CO₂e per year."),
        ]
    }
}
