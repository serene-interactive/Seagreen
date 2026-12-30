import Foundation
#if !STANDALONE_TESTS
import XCTest
#endif
import SeagreenCore

final class CarbonTests: XCTestCase {
    func testCarbonAndEquivalents() {
        XCTAssertEqual(CarbonMath.grams(energyWh: 1000, intensityGPerKWh: 400), 400, accuracy: 0.0001)
        XCTAssertEqual(CarbonMath.grams(energyWh: -5, intensityGPerKWh: 400), 0)
        let items = CarbonMath.equivalents(energyWh: 120, grams: 404)
        XCTAssertEqual(items.first { $0.id == "phone" }?.value ?? 0, 10, accuracy: 0.0001)
        XCTAssertEqual(items.first { $0.id == "car" }?.value ?? 0, 1, accuracy: 0.0001)
        XCTAssertEqual(items.first { $0.id == "tree" }?.value ?? 0, 6.766, accuracy: 0.01)
    }

    static var allTests: [(String, (CarbonTests) -> () throws -> Void)] = [
        ("testCarbonAndEquivalents", testCarbonAndEquivalents),
        ("testGridCatalogLoadsAndFallsBack", testGridCatalogLoadsAndFallsBack)
    ]

    func testGridCatalogLoadsAndFallsBack() throws {
        let path = URL(fileURLWithPath: #filePath)
            .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
            .appendingPathComponent("Resources/grid.json")
        let catalog = try GridCatalog.load(url: path)
        XCTAssertTrue(catalog.regions.count > 200)
        XCTAssertEqual(catalog.region("world").id, "world")
        XCTAssertNotNil(catalog.sources["epa-egrid-2023"])
        XCTAssertTrue(catalog.pickerRegions.contains { $0.group == "us-egrid" })
        XCTAssertEqual(GridCatalog.fallback.region("missing").id, "world")
    }
}
