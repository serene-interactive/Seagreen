import SwiftUI
import Charts
import SeagreenCore

enum TelemetryMetric: String, CaseIterable, Identifiable {
    case cpu = "CPU", power = "Power", memory = "Memory"
    var id: String { rawValue }
}

struct TelemetryChart: View {
    let points: [AppTelemetryPoint]
    @Binding var metric: TelemetryMetric

    private struct PlotPoint: Identifiable {
        let id: Int
        let date: Date
        let value: Double
    }

    private var plotted: [PlotPoint] {
        var result: [PlotPoint] = []
        for (index, p) in points.enumerated() {
            switch metric {
            case .cpu:
                if let v = p.cpu { result.append(PlotPoint(id: index, date: p.date, value: v)) }
            case .power:
                if let v = p.watts { result.append(PlotPoint(id: index, date: p.date, value: v)) }
            case .memory:
                result.append(PlotPoint(id: index, date: p.date, value: p.memoryGB))
            }
        }
        return result
    }

    private var yRange: ClosedRange<Double> {
        switch metric {
        case .cpu: return 0...max(100, (plotted.map(\.value).max() ?? 100) * 1.1)
        case .power: return 0...max(1, (plotted.map(\.value).max() ?? 1) * 1.2)
        case .memory: return 0...max(0.1, (plotted.map(\.value).max() ?? 0.1) * 1.2)
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text("Last five minutes").font(.system(size: 14, weight: .medium))
                Spacer()
                Picker("Metric", selection: $metric) {
                    ForEach(TelemetryMetric.allCases) { Text($0.rawValue).tag($0) }
                }.labelsHidden().pickerStyle(.segmented).frame(width: 220)
            }
            if plotted.isEmpty {
                Text("Samples appear here every two seconds while this item is running.").font(.system(size: 11)).foregroundStyle(Palette.muted).frame(maxWidth: .infinity, minHeight: 120, alignment: .center)
            } else {
                Chart(plotted) { point in
                    LineMark(x: .value("Time", point.date), y: .value(metric.rawValue, point.value))
                        .foregroundStyle(Palette.green).lineStyle(StrokeStyle(lineWidth: 2))
                }
                .chartYScale(domain: yRange)
                .chartXAxis { AxisMarks(values: .automatic(desiredCount: 5)) { _ in AxisValueLabel(format: .dateTime.hour().minute()); AxisGridLine().foregroundStyle(Palette.line.opacity(0.4)) } }
                .chartYAxis { AxisMarks(position: .leading, values: .automatic(desiredCount: 4)) { _ in AxisValueLabel(); AxisGridLine().foregroundStyle(Palette.line.opacity(0.5)) } }
                .frame(height: 150)
            }
        }
    }
}

struct FootprintView: View {
    @EnvironmentObject var model: AppModel

    private var region: GridRegion { model.gridRegion }
    private var source: GridSource? { model.gridSource }

    private var energyText: String {
        let wh = model.sessionEnergyWh
        return wh >= 1000 ? String(format: "%.2f kWh", wh / 1000) : String(format: "%.1f Wh", wh)
    }

    private var carbonText: String {
        let g = model.sessionGrams
        return g >= 1000 ? String(format: "%.2f kg CO₂e", g / 1000) : String(format: "%.2f g CO₂e", g)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 9) {
            Eyebrow(text: "Make the invisible visible")
            Text("Your footprint, with sources.").font(.system(size: 33, design: .serif))
            Text("Session energy is integrated from available power readings; carbon uses the grid region you choose. Estimates are labelled, never dressed up as measurements.").font(.system(size: 12)).foregroundStyle(Palette.muted)
        }
        HStack(alignment: .top, spacing: 14) {
            MetricCard(label: "Session energy", value: model.sessionEnergyWh >= 1000 ? String(format: "%.2f", model.sessionEnergyWh / 1000) : String(format: "%.1f", model.sessionEnergyWh), unit: model.sessionEnergyWh >= 1000 ? "kWh" : "Wh", detail: (model.sample?.power.map { $0.source == .estimate ? "Estimated" : "Measured" } ?? "No power reading") + " · since launch · \(durationText(model.sessionDuration))", icon: "bolt")
            MetricCard(label: "Carbon", value: model.sessionGrams >= 1000 ? String(format: "%.2f", model.sessionGrams / 1000) : String(format: "%.2f", model.sessionGrams), unit: model.sessionGrams >= 1000 ? "kg CO₂e" : "g CO₂e", detail: "\(region.name) · \(String(format: "%.0f", region.gco2Kwh)) g/kWh", icon: "globe.americas")
            MetricCard(label: "Grid intensity", value: String(format: "%.0f", region.gco2Kwh), unit: "g CO₂e/kWh", detail: "\(region.year.map { "\($0) · " } ?? "")\(source?.label ?? region.source)", icon: "chart.line.uptrend.xyaxis")
        }
        Panel(title: "Grid region") {
            HStack {
                VStack(alignment: .leading, spacing: 5) {
                    Text(region.name).font(.system(size: 18, weight: .medium, design: .serif))
                    Text("\(String(format: "%.1f", region.gco2Kwh)) g CO₂e per kWh · \(region.year.map { "\($0) average · " } ?? "")\(source?.label ?? region.source)").font(.system(size: 12)).foregroundStyle(Palette.muted)
                    if let source { Text(source.detail).font(.system(size: 11)).foregroundStyle(Palette.muted).lineLimit(2) }
                }
                Spacer()
                Menu {
                    ForEach(["us-egrid", "world"], id: \.self) { group in
                        Section(group == "us-egrid" ? "United States · eGRID2023 subregions" : "World · OWID / Ember") {
                            ForEach(model.grid.pickerRegions.filter { $0.group == group }) { item in
                                Button("\(item.name) · \(String(format: "%.0f", item.gco2Kwh)) g/kWh") { model.setGridRegion(item.id) }
                            }
                        }
                    }
                } label: { Label("Change region", systemImage: "map") }.fixedSize()
            }
            if let source, let url = URL(string: source.url) {
                Button("Open data source") { NSWorkspace.shared.open(url) }.buttonStyle(SecondaryButton())
            }
            Text("Source-dated intensity; values are not real-time grid telemetry. Pick your U.S. eGRID subregion for a sharper number than the national average.").font(.system(size: 11)).foregroundStyle(Palette.muted).fixedSize(horizontal: false, vertical: true)
        }
        Panel(title: "Power estimate fallback") {
            HStack {
                Text("When no measured source answers, estimate CPU package power from CPU load using the same model as the Windows dashboard.").font(.system(size: 12)).foregroundStyle(Palette.muted).fixedSize(horizontal: false, vertical: true)
                Spacer()
                Picker("Power estimate", selection: Binding(get: { model.powerEstimateProfile }, set: { model.setPowerEstimateProfile($0) })) {
                    ForEach(PowerEstimateProfile.allCases) { Text($0.label).tag($0) }
                }.labelsHidden().frame(width: 250)
            }
            Text("Measured battery or powermetrics readings always win. Estimated values are labelled and excluded from comparisons against measured sources.").font(.system(size: 11)).foregroundStyle(Palette.muted)
        }
        Panel(title: "Eco-equivalents") {
            Text("Illustrative comparisons, with assumptions stated.").font(.system(size: 11)).foregroundStyle(Palette.muted)
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 190), spacing: 12)], spacing: 12) {
                ForEach(model.sessionEquivalents) { item in
                    VStack(alignment: .leading, spacing: 6) {
                        Text(item.label).font(.system(size: 11, weight: .medium)).foregroundStyle(Palette.muted)
                        HStack(alignment: .firstTextBaseline, spacing: 4) {
                            Text(item.value >= 100 ? String(format: "%.0f", item.value) : String(format: "%.1f", item.value)).font(.system(size: 24, design: .rounded)).monospacedDigit()
                            Text(item.unit).font(.system(size: 11)).foregroundStyle(Palette.muted)
                        }
                        Text(item.note).font(.system(size: 10)).foregroundStyle(Palette.muted).fixedSize(horizontal: false, vertical: true)
                    }.padding(14).frame(maxWidth: .infinity, alignment: .leading).background(Palette.paper.opacity(0.7), in: RoundedRectangle(cornerRadius: 12))
                }
            }
        }
        Panel(title: "How this is measured") {
            Text("Seagreen integrates adjacent same-source power readings into Wh; sleep gaps, missing samples and source changes add no energy. On a MacBook, whole-device battery discharge works while unplugged; optional powermetrics files provide CPU or CPU+GPU+ANE estimates. Carbon is energy × the grid region's source-dated intensity; it is not a live utility meter.").font(.system(size: 12)).foregroundStyle(Palette.muted).lineSpacing(4).fixedSize(horizontal: false, vertical: true)
        }
    }
}
