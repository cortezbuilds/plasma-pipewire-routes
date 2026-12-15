pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PC
import org.kde.plasma.plasma5support as Support

PlasmoidItem {
    id: root

    // KPackage may live in a user or system data directory, including spaces.
    readonly property string script: decodeURIComponent(Qt.resolvedUrl("../code/routes.py").toString().slice(7))
    readonly property string command: "python3 -I '" + script.replace(/'/g, "'\\''") + "'"
    readonly property bool vertical: Plasmoid.formFactor === PlasmaCore.Types.Vertical
    readonly property bool panel: vertical || Plasmoid.formFactor === PlasmaCore.Types.Horizontal
    preferredRepresentation: panel ? compactRepresentation : fullRepresentation

    property string launchError: ""
    RouteStatus { id: readings }
    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: readings.now = Date.now()
    }
    Support.DataSource {
        engine: "executable"
        connectedSources: [root.command]
        interval: root.expanded || !root.panel ? 2000 : 5000
        onNewData: (source, data) => readings.receive(data)
    }
    Support.DataSource {
        id: launcher
        engine: "executable"
        onNewData: (source, data) => {
            disconnectSource(source)
            if (data["exit code"] !== 0)
                root.launchError = (data.stderr || qsTr("Could not start %1").arg(source)).trim().slice(0, 160)
        }
    }

    toolTipMainText: readings.headline
    toolTipSubText: readings.detail
    toolTipTextFormat: Text.PlainText
    compactRepresentation: Item {
        Layout.minimumWidth: panelRow.implicitWidth + Kirigami.Units.smallSpacing * 2
        Layout.preferredWidth: Layout.minimumWidth
        Layout.minimumHeight: panelRow.implicitHeight
        Layout.preferredHeight: panelRow.implicitHeight + Kirigami.Units.smallSpacing * 2
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: readings.headline + ". " + readings.detail
        Accessible.onPressAction: root.expanded = !root.expanded
        Keys.onSpacePressed: root.expanded = !root.expanded
        Keys.onReturnPressed: root.expanded = !root.expanded
        MouseArea {
            anchors.fill: parent
            onClicked: root.expanded = !root.expanded
        }
        RowLayout {
            id: panelRow
            anchors.centerIn: parent
            spacing: Kirigami.Units.smallSpacing
            Kirigami.Icon {
                source: readings.symbol
                color: readings.accent
                isMask: true
                implicitWidth: Kirigami.Units.iconSizes.smallMedium
                implicitHeight: implicitWidth
            }
            PC.Label {
                visible: !root.vertical
                text: readings.status === "active" ? String(readings.graph.active) : readings.status === "idle" ? qsTr("Idle")
                    : readings.status === "error" ? qsTr("Error") : readings.status === "notice" ? qsTr("Check") : "?"
            }
        }
    }

    fullRepresentation: Dashboard {
        monitor: readings
        launchError: root.launchError
        onSetProfile: (serial, profileIndex) => {
            if (/^[0-9]+$/.test(serial) && profileIndex >= 0) {
                root.launchError = ""
                launcher.connectSource(root.command + " --set-profile " + serial + " " + profileIndex)
            }
        }
        onLaunch: command => {
            root.launchError = ""
            launcher.connectSource(command === "flatpak run org.sonusmix.Sonusmix" ? root.command + " --sonusmix" : command)
        }
    }
}
