import QtQuick
import org.kde.kirigami as Kirigami

// Shared by the panel, popup and offline preview.
QtObject {
    property var report: ({ state: "loading" })
    property double now: Date.now()
    property double lastResponse: Date.now()
    readonly property bool stale: Math.abs(now - (report.checked || lastResponse)) > 15000
    readonly property var graph: stale ? ({state: "unknown", reason: qsTr("Updates stopped. Check Python 3 and the Plasma executable data engine.")}) : report
    readonly property string status: graph.state
    readonly property var output: graph.nodes ? graph.nodes[graph.defaultId] : null
    readonly property string headline: {
        switch (status) {
        case "active": return graph.active === 1 ? qsTr("1 active stream") : qsTr("%1 active streams").arg(graph.active)
        case "idle": return qsTr("No active streams")
        case "error": return qsTr("PipeWire error")
        case "notice": return qsTr("Check routing")
        case "unknown": return stale ? qsTr("Updates stopped") : qsTr("Graph unavailable")
        default: return qsTr("Reading PipeWire…")
        }
    }
    readonly property string detail: {
        if (graph.reason) return graph.reason
        if (graph.issues?.length) return graph.issues[0]
        if (graph.notes?.length) return graph.notes[0]
        if (output) {
            const defaultText = qsTr("Default: %1").arg(output.label) + (output.muted ? qsTr(" · Muted") : "")
            const destinations = []
            for (const stream of graph.routes) {
                for (const path of stream.paths) {
                    const end = path.hops[path.hops.length - 1]
                    if (path.active && !destinations.includes(end)) destinations.push(end)
                }
            }
            if (destinations.length && (destinations.length > 1 || destinations[0] !== output.id)) {
                const names = destinations.map(id => graph.nodes[id].label).join(", ")
                return qsTr("To: %1").arg(names) + "\n" + defaultText
            }
            return defaultText
        }
        return ""
    }
    readonly property color accent: status === "error" ? Kirigami.Theme.negativeTextColor
        : status === "notice" ? Kirigami.Theme.neutralTextColor
        : status === "active" ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.textColor
    readonly property string symbol: status === "error" ? "dialog-error-symbolic"
        : status === "notice" ? "dialog-warning-symbolic" : status === "unknown" ? "dialog-question-symbolic"
        : status === "active" ? "audio-volume-high-symbolic" : "audio-card-symbolic"

    function receive(data) {
        now = Date.now()
        lastResponse = now
        try {
            const next = JSON.parse(data.stdout || "")
            if (!Number.isFinite(next.checked) || next.checked <= 0
                    || !["unknown", "active", "idle", "notice", "error"].includes(next.state)
                    || (next.state !== "unknown" && !(next.nodes && Array.isArray(next.routes)
                    && Array.isArray(next.outputs) && Array.isArray(next.notes) && Array.isArray(next.issues))))
                throw new Error("Invalid snapshot")
            report = next
        } catch (error) {
            report = {state: "unknown", reason: (data.stderr || qsTr("No valid report. Check Python 3 and reinstall the widget.")).trim().slice(0, 220)}
        }
    }
}
