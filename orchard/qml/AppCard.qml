import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// One app in a list or grid: icon, name, summary, where it comes from.
ItemDelegate {
    id: card
    property var app
    implicitHeight: 76
    onClicked: win.openApp(app.key)

    background: Rectangle {
        radius: 6
        color: card.hovered ? Qt.darker(palette.base, 1.04) : palette.base
        border.color: Qt.rgba(0, 0, 0, 0.08)
    }
    contentItem: RowLayout {
        spacing: 12
        Image {
            Layout.preferredWidth: 48; Layout.preferredHeight: 48
            source: app.icon
            sourceSize.width: 48; sourceSize.height: 48
            fillMode: Image.PreserveAspectFit
            asynchronous: true
            onStatusChanged: if (status === Image.Error) source = "image://theme/application-x-executable"
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            RowLayout {
                Label { text: app.name; font.bold: true; elide: Text.ElideRight; Layout.maximumWidth: card.width - 200 }
                Label {
                    visible: app.installed
                    text: qsTr("Installed")
                    color: win.accent
                    font.pixelSize: 11
                }
            }
            Label { text: app.summary; opacity: 0.75; elide: Text.ElideRight; Layout.fillWidth: true }
            Label { text: app.sources.join(" · "); opacity: 0.55; font.pixelSize: 11 }
        }
        BusyIndicator { visible: app.busy; running: visible; Layout.preferredWidth: 24; Layout.preferredHeight: 24 }
    }
}
