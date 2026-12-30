import Foundation
let suites: [(String, [(String, () throws -> Void)])] = [
    ("MeasurementTests", MeasurementTests.allTests.map { name, test in (name, { try test(MeasurementTests())() }) }),
    ("CarbonTests", CarbonTests.allTests.map { name, test in (name, { try test(CarbonTests())() }) })
]
let total = suites.reduce(0) { $0 + $1.1.count }
for (suite, tests) in suites {
    for (name, run) in tests {
        let before = testFailures
        do { try run() } catch { testFailures += 1; print("FAIL \(name): \(error)") }
        if testFailures == before { print("PASS \(name)") }
    }
}
print("\(total) tests; \(testFailures) failures")
exit(testFailures == 0 ? 0 : 1)
