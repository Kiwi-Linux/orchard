import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Page {
    id: page
    property string listTitle
    property var fetch
    property var items: []
    function reload() { if (fetch && backend.loaded) items = fetch() }
    Component.onCompleted: reload()
    Connections {
        target: backend
        function onAppsChanged() { page.reload() }
        function onLoadedChanged() { page.reload() }
    }
    background: null

    ListView {
        id: list
        anchors.fill: parent
        anchors.margins: 16
        spacing: 8
        clip: true
        model: page.items
        header: Label {
            text: page.listTitle + (page.items.length ? "  (" + page.items.length + ")" : "")
            font.pixelSize: 18; font.bold: true
            bottomPadding: 12
        }
        delegate: AppCard { app: modelData; width: list.width }
        ScrollBar.vertical: ScrollBar { }
        Label {
            anchors.centerIn: parent
            visible: backend.loaded && page.items.length === 0
            text: qsTr("Nothing here.")
            opacity: 0.6
        }
    }
}
