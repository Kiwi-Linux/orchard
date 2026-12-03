import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Page {
    background: null
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 12
        RowLayout {
            Layout.fillWidth: true
            Label {
                Layout.fillWidth: true
                text: backend.checking ? "Looking for updates…"
                    : backend.updateCount ? backend.updateCount + " updates available" : "Everything is up to date"
                font.pixelSize: 18; font.bold: true
            }
            Button {
                text: "Check now"
                icon.name: "view-refresh"
                enabled: !backend.working && !backend.checking
                onClicked: backend.checkUpdates(true)
            }
            Button {
                text: "Update all"
                highlighted: true
                icon.name: "update-none"
                enabled: backend.updateCount > 0 && !backend.working
                onClicked: backend.upgradeAll()
            }
        }
        Label {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            opacity: 0.7
            text: "A Btrfs snapshot is taken before Debian packages change, so you can go back from the boot menu."
        }
        ListView {
            id: list
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: backend.updates
            delegate: ItemDelegate {
                width: list.width
                contentItem: RowLayout {
                    Label { text: modelData.name; Layout.fillWidth: true; elide: Text.ElideRight }
                    Label { text: modelData.detail; opacity: 0.6; font.pixelSize: 12 }
                    Label { text: modelData.source; opacity: 0.6; font.pixelSize: 12; Layout.preferredWidth: 60 }
                }
            }
            ScrollBar.vertical: ScrollBar { }
        }
    }
}
