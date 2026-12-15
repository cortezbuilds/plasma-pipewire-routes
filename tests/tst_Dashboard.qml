import QtQuick
import QtTest
import org.kde.kirigami as Kirigami
import "../package/contents/ui"
import "../dist/Fixtures.js" as Fixtures

Rectangle {
    width: 420
    height: 410
    color: Kirigami.Theme.backgroundColor

    Dashboard {
        id: popup
        anchors.fill: parent
    }
    SignalSpy {
        id: launchSpy
        target: popup
        signalName: "launch"
    }

    TestCase {
        name: "Dashboard"
        when: windowShown

        function loadReport(state) {
            const report = Fixtures.reports[state]
            report.checked = Date.now()
            popup.monitor.receive({stdout: JSON.stringify(report)})
            compare(popup.monitor.status, state)
            verify(waitForRendering(popup))
        }

        function click(name) {
            const item = findChild(popup, name)
            verify(item && item.visible && item.enabled, name)
            mouseClick(item)
            return item
        }

        function test_activeRoute() {
            loadReport("active")
            compare(popup.monitor.detail, "To: USB Audio DAC\nDefault: Built-in Speakers")
            grabImage(popup.parent).save("dist/routes.png")
            click("graph")
            compare(launchSpy.count, 1)
            compare(launchSpy.signalArguments[0][0], "qpwgraph")
        }

        function test_deviceLossAndRecovery() {
            loadReport("active")
            click("outputsTab")
            verify(waitForRendering(popup))
            tryCompare(click("output-0"), "open", true)
            loadReport("unknown")
            verify(!findChild(popup, "outputsTab").visible)
            tryVerify(() => !findChild(popup, "output-0"))
            loadReport("idle")
            verify(click("detailsTab").checked)
            verify(click("routesTab").checked)
            loadReport("error")
            loadReport("notice")
        }

        function test_staleAndInvalidData() {
            loadReport("active")
            popup.monitor.now += 16000
            verify(popup.monitor.stale)
            compare(popup.monitor.status, "unknown")
            popup.monitor.receive({stdout: "{", stderr: "Missing helper"})
            compare(popup.monitor.detail, "Missing helper")
            loadReport("active")
        }
    }
}
