pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC

Item {
    id: root
    property RouteStatus monitor: RouteStatus {}
    readonly property var graph: monitor.graph
    property string launchError: ""
    signal launch(string command)
    signal setProfile(string serial, int profileIndex)

    Layout.minimumWidth: Kirigami.Units.gridUnit * 16
    Layout.preferredWidth: Kirigami.Units.gridUnit * 23
    Layout.minimumHeight: Kirigami.Units.gridUnit * 15
    Layout.preferredHeight: Kirigami.Units.gridUnit * 26
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing
        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.largeSpacing
            Kirigami.Icon {
                implicitWidth: Kirigami.Units.iconSizes.medium
                implicitHeight: implicitWidth
                source: root.monitor.symbol
                isMask: true
                color: root.monitor.accent
            }
            ColumnLayout {
                spacing: 2
                PC.Label {
                    text: root.monitor.headline
                    Layout.fillWidth: true
                    font.weight: Font.DemiBold
                    font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.2
                    wrapMode: Text.Wrap
                }
                PC.Label {
                    Layout.fillWidth: true
                    visible: text.length > 0
                    textFormat: Text.PlainText
                    text: root.monitor.detail
                    wrapMode: Text.Wrap
                    maximumLineCount: 3
                    elide: Text.ElideRight
                    opacity: 0.85
                }
            }
        }
        PC.TabBar {
            id: tabs
            visible: !!root.graph.nodes
            Layout.fillWidth: true
            PC.TabButton { objectName: "routesTab"; text: qsTr("Routes") }
            PC.TabButton { objectName: "outputsTab"; text: root.graph.outputs ? qsTr("Outputs (%1)").arg(root.graph.outputs.length) : qsTr("Outputs") }
            PC.TabButton { objectName: "detailsTab"; text: qsTr("Details") }
        }
        PC.ScrollView {
            id: view
            Layout.fillHeight: true
            Layout.fillWidth: true
            Layout.minimumHeight: 0
            Layout.minimumWidth: 0
            leftPadding: mirrored ? Kirigami.Units.largeSpacing : 0
            rightPadding: mirrored ? 0 : Kirigami.Units.largeSpacing
            contentWidth: availableWidth
            clip: true
            Connections {
                target: tabs
                function onCurrentIndexChanged() { (view.contentItem as Flickable).contentY = 0 }
            }
            ColumnLayout {
                width: view.availableWidth
                spacing: Kirigami.Units.largeSpacing
                Routes {
                    Layout.fillWidth: true
                    visible: tabs.currentIndex === 0 && !!root.graph.nodes
                    graph: root.graph
                }
                Diagnostics {
                    onSetProfile: (serial, profileIndex) => root.setProfile(serial, profileIndex)
                    Layout.fillWidth: true
                    visible: tabs.currentIndex !== 0 || !root.graph.nodes
                    graph: root.graph
                    outputsPage: tabs.currentIndex === 1 && !!root.graph.nodes
                }
            }
        }
        Kirigami.Separator { Layout.fillWidth: true }
        PC.Label {
            visible: root.launchError.length > 0
            Layout.fillWidth: true
            text: root.launchError
            textFormat: Text.PlainText
            wrapMode: Text.Wrap
        }
        GridLayout {
            columns: 2
            Layout.fillWidth: true
            Repeater {
                model: ["mixer", "graph", "jamesdsp", "sonusmix"]
                delegate: PC.Button {
                    flat: true
                    id: tool
                    Layout.fillWidth: true
                    required property string modelData
                    readonly property string program: root.graph.tools?.[modelData] || ""
                    visible: program.length > 0
                    text: modelData === "mixer" ? qsTr("Mixer") : modelData === "graph" ? qsTr("Patchbay") : modelData === "jamesdsp" ? "JamesDSP" : "Sonusmix"
                    Accessible.description: modelData === "sonusmix" ? qsTr("Edit connections in Sonusmix. The 0.1.1 Flatpak opens a temporary live matrix.") : text
                    PC.ToolTip.text: Accessible.description
                    PC.ToolTip.visible: hovered
                    objectName: modelData
                    onClicked: root.launch(tool.program)
                }
            }
            PC.Label {
                Layout.columnSpan: 2
                Layout.alignment: Qt.AlignRight
                Layout.minimumWidth: 0
                elide: Text.ElideLeft
                text: root.graph.checked ? Qt.formatTime(new Date(root.graph.checked), "hh:mm:ss") : "—"
                font: Kirigami.Theme.smallFont
                opacity: 0.8
                Accessible.name: qsTr("Last checked: %1").arg(text)
            }
        }
    }
}
