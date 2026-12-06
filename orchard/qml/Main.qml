import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Controls.impl

ApplicationWindow {
    id: win
    width: 1060
    height: 720
    minimumWidth: 760
    minimumHeight: 500
    visible: true
    title: "Kiwi Orchard"

    readonly property color accent: "#5A8F29"
    readonly property color accentDark: "#1E4D2B"
    property string section: "explore"

    function go(sectionName) {
        section = sectionName
        search.text = ""
        if (sectionName === "explore") stack.replace(null, explorePage)
        else if (sectionName === "installed") stack.replace(null, listPage, { listTitle: qsTr("Installed"), fetch: () => backend.installed() })
        else if (sectionName === "updates") stack.replace(null, updatesPage)
        else if (sectionName === "settings") stack.replace(null, settingsPage)
    }
    function openApp(key) { stack.push(appPage, { key: key }) }
    function openCategory(c) { stack.push(listPage, { listTitle: c.name, fetch: () => backend.category(c.id) }) }

    Component.onCompleted: {
        if (startUpdates) go("updates")
        else if (startSearch) search.text = startSearch
    }
    Connections {
        target: backend
        function onLoadedChanged() { if (startApp) win.openApp(startApp) }
        function onMessage(text) { toast.show(text) }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // ---- navigation (same look as Kinstaller and Kiwi Welcome) -----------
        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: 210
            color: win.accentDark
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 4
                RowLayout {
                    spacing: 10
                    Image { source: "image://theme/kiwi-logo"; sourceSize.width: 36; sourceSize.height: 36 }
                    Label { text: "Orchard"; color: "white"; font.pixelSize: 19; font.bold: true }
                }
                Item { height: 20 }
                NavItem { name: "explore"; text: qsTr("Explore"); iconName: "compass" }
                NavItem { name: "installed"; text: qsTr("Installed"); iconName: "view-list-details" }
                NavItem { name: "updates"; text: qsTr("Updates"); iconName: "update-none"; badge: backend.updateCount }
                Item { Layout.fillHeight: true }
                NavItem { name: "settings"; text: qsTr("Settings"); iconName: "configure" }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0
            // ---- back + search ------------------------------------------------
            RowLayout {
                Layout.fillWidth: true
                Layout.margins: 10
                ToolButton {
                    icon.name: "go-previous"
                    enabled: stack.depth > 1
                    onClicked: stack.pop()
                    ToolTip.text: qsTr("Back"); ToolTip.visible: hovered
                }
                Item { Layout.fillWidth: true }
                TextField {
                    id: search
                    Layout.preferredWidth: Math.min(480, win.width * 0.45)
                    placeholderText: backend.loaded ? qsTr("Search apps in Debian and Flathub") : qsTr("Loading the catalog…")
                    enabled: backend.loaded
                    onTextChanged: searchTimer.restart()
                    Timer {
                        id: searchTimer
                        interval: 250
                        onTriggered: {
                            if (search.text.trim() === "") { if (win.section === "search") win.go("explore"); return }
                            win.section = "search"
                            stack.replace(null, listPage, { listTitle: qsTr("Results for “%1”").arg(search.text),
                                                            fetch: () => backend.search(search.text) })
                        }
                    }
                }
                Item { Layout.fillWidth: true }
                Item { implicitWidth: 40 }
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: palette.mid; opacity: 0.4 }
            StackView {
                id: stack
                Layout.fillWidth: true
                Layout.fillHeight: true
                initialItem: explorePage
                clip: true
            }
            // ---- running tasks ----------------------------------------------
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: backend.working ? 52 : 0
                visible: backend.working
                color: Qt.darker(palette.window, 1.04)
                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 12
                    BusyIndicator { running: backend.working; Layout.preferredWidth: 28; Layout.preferredHeight: 28 }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Label { text: backend.status; elide: Text.ElideRight; Layout.fillWidth: true }
                        ProgressBar {
                            Layout.fillWidth: true
                            indeterminate: backend.progress < 0
                            value: Math.max(0, backend.progress)
                        }
                    }
                    Label { visible: backend.queue.length > 1; text: qsTr("%1 waiting").arg(backend.queue.length - 1); opacity: 0.7 }
                }
            }
        }
    }

    // ---- pages ----------------------------------------------------------------
    Component { id: explorePage; ExplorePage { } }
    Component { id: listPage; AppListPage { } }
    Component { id: appPage; AppPage { } }
    Component { id: updatesPage; UpdatesPage { } }
    Component { id: settingsPage; SettingsPage { } }

    // ---- small pieces -------------------------------------------------------
    component NavItem: ItemDelegate {
        id: nav
        property string name
        property string iconName
        property int badge: 0
        readonly property bool current: win.section === name
        Layout.fillWidth: true
        onClicked: win.go(name)
        background: Rectangle {
            radius: 6
            color: nav.current ? Qt.rgba(1, 1, 1, 0.14) : (nav.hovered ? Qt.rgba(1, 1, 1, 0.06) : "transparent")
        }
        contentItem: RowLayout {
            spacing: 10
            IconImage {
                Layout.leftMargin: 6
                name: nav.iconName
                sourceSize.width: 18; sourceSize.height: 18
                color: nav.current ? "white" : "#c4dcc9"
            }
            Label {
                Layout.fillWidth: true
                text: nav.text
                color: nav.current ? "white" : "#c4dcc9"
                font.bold: nav.current
                font.pixelSize: 14
                elide: Text.ElideRight
            }
            Rectangle {
                visible: nav.badge > 0
                Layout.preferredWidth: Math.max(22, cnt.implicitWidth + 10); Layout.preferredHeight: 20; radius: 10
                color: win.accent
                Label { id: cnt; anchors.centerIn: parent; text: nav.badge; color: "white"; font.pixelSize: 11; font.bold: true }
            }
        }
    }

    Popup {
        id: toast
        function show(t) { toastText.text = t; open(); toastTimer.restart() }
        x: (win.width - width) / 2
        y: win.height - height - 80
        padding: 12
        background: Rectangle { color: "#2b2b2b"; radius: 6; opacity: 0.95 }
        Label { id: toastText; color: "white"; wrapMode: Text.WordWrap; width: Math.min(implicitWidth, 560) }
        Timer { id: toastTimer; interval: 6000; onTriggered: toast.close() }
    }
}
