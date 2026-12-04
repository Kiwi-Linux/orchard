import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: page
    contentWidth: availableWidth
    property var picks: []
    function reload() { picks = backend.loaded ? backend.picks() : [] }
    Component.onCompleted: reload()
    Connections {
        target: backend
        function onAppsChanged() { page.reload() }
        function onLoadedChanged() { page.reload() }
    }

    ColumnLayout {
        width: page.availableWidth
        spacing: 16

        Item { height: 8 }
        Label {
            Layout.leftMargin: 24
            text: qsTr("Categories")
            font.pixelSize: 18; font.bold: true
        }
        GridLayout {
            Layout.leftMargin: 24; Layout.rightMargin: 24
            Layout.fillWidth: true
            columns: Math.max(2, Math.floor((page.availableWidth - 48) / 200))
            columnSpacing: 10; rowSpacing: 10
            Repeater {
                model: backend.categories
                delegate: Button {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 56
                    enabled: backend.loaded
                    icon.source: modelData.icon
                    icon.width: 28; icon.height: 28
                    icon.color: "transparent"
                    text: modelData.name.replace("&", "&&")
                    display: AbstractButton.TextBesideIcon
                    onClicked: win.openCategory(modelData)
                }
            }
        }

        Label {
            Layout.leftMargin: 24
            Layout.topMargin: 8
            text: qsTr("Kiwi's picks")
            font.pixelSize: 18; font.bold: true
        }
        BusyIndicator { visible: !backend.loaded; running: visible; Layout.alignment: Qt.AlignHCenter }
        GridLayout {
            Layout.leftMargin: 24; Layout.rightMargin: 24; Layout.bottomMargin: 24
            Layout.fillWidth: true
            columns: Math.max(1, Math.floor((page.availableWidth - 48) / 300))
            columnSpacing: 10; rowSpacing: 10
            Repeater {
                model: page.picks
                delegate: AppCard { app: modelData; Layout.fillWidth: true }
            }
        }
    }
}
