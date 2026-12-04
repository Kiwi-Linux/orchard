import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Page {
    background: null
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 12
        Label { text: qsTr("Settings"); font.pixelSize: 18; font.bold: true }

        Label { text: qsTr("When an app is in both Debian and Flathub, suggest:"); Layout.topMargin: 8 }
        ButtonGroup { id: pref }
        RadioButton {
            ButtonGroup.group: pref
            text: qsTr("Debian: fits the system, updated with it")
            checked: backend.preferredSource === "apt"
            onToggled: if (checked) backend.setPreferredSource("apt")
        }
        RadioButton {
            ButtonGroup.group: pref
            text: qsTr("Flathub: newer versions, runs in a sandbox")
            enabled: backend.flatpakAvailable
            checked: backend.preferredSource === "flatpak"
            onToggled: if (checked) backend.setPreferredSource("flatpak")
        }
        Label {
            visible: !backend.flatpakAvailable
            text: qsTr("Flatpak is not installed, so Flathub apps are not shown.")
            opacity: 0.7
        }
        Label {
            Layout.topMargin: 16
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            opacity: 0.7
            text: qsTr("Orchard also works in a terminal: try <b>orchard search</b>, <b>orchard install</b> and <b>orchard upgrade</b>.")
            textFormat: Text.StyledText
        }
        Item { Layout.fillHeight: true }
    }
}
