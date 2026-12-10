import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 2.15

ApplicationWindow {
    id: root
    objectName: "cddWindow"
    property var vm: null

    visible: true
    width: 1220
    height: 860
    minimumWidth: 720
    minimumHeight: 520
    title: root.vm ? root.vm.title : "CDD 生成式 UI · 未加载"
    color: "#f5f7fa"

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 12

        Frame {
            Layout.fillWidth: true
            background: Rectangle {
                color: "#ffffff"
                border.color: "#d8dee9"
                radius: 6
            }
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 12
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    Label {
                        text: root.vm ? root.vm.title : "CDD 生成式 UI"
                        font.pixelSize: 20
                        font.bold: true
                        Layout.fillWidth: true
                    }
                    Label {
                        text: root.vm ? root.vm.status : "尚未加载"
                        color: "#546e7a"
                        wrapMode: Text.Wrap
                        horizontalAlignment: Text.AlignRight
                        Layout.fillWidth: true
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Label { text: "降级级别" }
                    ComboBox {
                        id: levelBox
                        objectName: "levelBox"
                        model: root.vm ? root.vm.fallbackLevels : []
                        currentIndex: root.vm && root.vm.fallbackLevel === "L4" ? 3
                                    : root.vm && root.vm.fallbackLevel === "L3" ? 2
                                    : root.vm && root.vm.fallbackLevel === "L2" ? 1 : 0
                        onActivated: function(index) {
                            if (root.vm) root.vm.setFallback(root.vm.fallbackLevels[index])
                        }
                        delegate: ItemDelegate { id: levelItem; required property var model; text: levelItem.model.modelData }
                        Accessible.name: "降级级别选择"
                    }
                    Label {
                        text: "达标线 " + (root.vm ? (root.vm.threshold * 100).toFixed(0) : "—") + "%"
                        color: "#455a64"
                    }
                    Label {
                        text: "条件数 " + (root.vm ? root.vm.conditionCount : "—")
                        color: "#455a64"
                    }
                    Label {
                        text: "可判定率 " + (root.vm ? (root.vm.decidableRate * 100).toFixed(0) : "—") + "%"
                        color: "#455a64"
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    TextField {
                        id: tableField
                        objectName: "tableField"
                        Layout.fillWidth: true
                        placeholderText: "条件表 JSON 路径"
                        text: root.vm ? root.vm.tablePath : ""
                        Accessible.name: "条件表路径"
                    }
                    TextField {
                        id: instanceField
                        objectName: "instanceField"
                        Layout.fillWidth: true
                        placeholderText: "实例 JSON 路径"
                        text: root.vm ? root.vm.instancePath : ""
                        Accessible.name: "实例路径"
                    }
                    Button {
                        objectName: "loadButton"
                        text: "重新加载"
                        onClicked: {
                            if (root.vm) root.vm.load(tableField.text, instanceField.text)
                        }
                    }
                    Button {
                        objectName: "refreshButton"
                        text: "重算"
                        onClicked: {
                            if (root.vm) root.vm.refresh()
                        }
                    }
                }
            }
        }

        GridLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            columns: root.width >= 980 ? 2 : 1
            rowSpacing: 12
            columnSpacing: 12

            GroupBox {
                title: "约束满足度"
                Layout.fillWidth: true
                Layout.minimumHeight: 190
                background: Rectangle { color: "#ffffff"; border.color: "#d8dee9"; radius: 6 }
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 6
                    RowLayout {
                        Layout.fillWidth: true
                        Label {
                            objectName: "scoreLabel"
                            text: root.vm && root.vm.hasData ? "满足度 " + (root.vm.score * 100).toFixed(1) + "%" : "满足度 —"
                            font.pixelSize: 24
                            font.bold: true
                            color: root.vm && root.vm.hasData && root.vm.qualified ? "#2e7d32" : "#b71c1c"
                            Layout.fillWidth: true
                        }
                        Label {
                            objectName: "verdictLabel"
                            text: !root.vm || !root.vm.hasData ? "未加载"
                                : root.vm.qualified ? "达标" : "未达标"
                            font.bold: true
                        }
                    }
                    Label {
                        text: root.vm && root.vm.hasData
                            ? "实例 " + root.vm.instanceId + " · 条件表 " + root.vm.tableVersion + " · 级别 " + root.vm.fallbackLevel
                            : "加载条件表后显示算分明细"
                        wrapMode: Text.Wrap
                        Layout.fillWidth: true
                    }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 6
                        Repeater {
                            model: root.vm && root.vm.hasData ? root.vm.reasons : []
                            delegate: Rectangle {
                                id: reasonRow
                                required property var model
                                radius: 4
                                color: "#ffebee"
                                border.color: "#ef9a9a"
                                implicitHeight: 26
                                implicitWidth: reasonText.implicitWidth + 16
                                Label {
                                    id: reasonText
                                    anchors.centerIn: parent
                                    text: reasonRow.model.modelData
                                    font.pixelSize: 12
                                    color: "#b71c1c"
                                }
                            }
                        }
                    }
                }
            }

            GroupBox {
                title: "布局树（来自 LayoutNode）"
                Layout.fillWidth: true
                Layout.minimumHeight: 190
                background: Rectangle { color: "#ffffff"; border.color: "#d8dee9"; radius: 6 }
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 4
                    Repeater {
                        objectName: "layoutRepeater"
                        model: root.vm && root.vm.hasData ? root.vm.layoutRows : []
                        delegate: Rectangle {
                            id: layoutRow
                            required property var model
                            Layout.fillWidth: true
                            implicitHeight: 32
                            radius: 4
                            color: layoutRow.model.modelData.depth === 0 ? "#e3f2fd" : "#fafafa"
                            border.color: layoutRow.model.modelData.visible ? "#90caf9" : "#d5d5d5"
                            opacity: layoutRow.model.modelData.visible ? 1.0 : 0.5
                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 8 + layoutRow.model.modelData.depth * 14
                                anchors.rightMargin: 8
                                Label {
                                    text: layoutRow.model.modelData.role
                                    font.bold: layoutRow.model.modelData.depth === 0
                                    Layout.fillWidth: true
                                }
                                Label {
                                    text: layoutRow.model.modelData.state + (layoutRow.model.modelData.enabled ? "" : " · 不可用")
                                    color: layoutRow.model.modelData.visible ? "#37474f" : "#78909c"
                                }
                            }
                        }
                    }
                }
            }

            GroupBox {
                title: "条件判定"
                Layout.fillWidth: true
                Layout.minimumHeight: 240
                background: Rectangle { color: "#ffffff"; border.color: "#d8dee9"; radius: 6 }
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 3
                    Repeater {
                        objectName: "conditionRepeater"
                        model: root.vm && root.vm.hasData ? root.vm.conditionRows : []
                        delegate: Rectangle {
                            id: conditionRow
                            required property var model
                            Layout.fillWidth: true
                            implicitHeight: 40
                            color: conditionRow.model.modelData.state === "命中" ? "#e8f5e9"
                                : conditionRow.model.modelData.state === "让渡" ? "#fff3e0"
                                : conditionRow.model.modelData.state === "不适用" ? "#f5f5f5" : "#ffebee"
                            radius: 4
                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 6
                                Label {
                                    text: conditionRow.model.modelData.tier + " · " + conditionRow.model.modelData.id
                                    font.bold: true
                                    Layout.preferredWidth: 190
                                }
                                Label {
                                    text: conditionRow.model.modelData.desc
                                    elide: Text.ElideRight
                                    Layout.fillWidth: true
                                }
                                Label {
                                    text: conditionRow.model.modelData.state + " · 实测 " + conditionRow.model.modelData.actual
                                    Layout.preferredWidth: 170
                                    horizontalAlignment: Text.AlignRight
                                }
                            }
                        }
                    }
                }
            }

            GroupBox {
                title: "输入值与兜底留痕"
                Layout.fillWidth: true
                Layout.minimumHeight: 240
                background: Rectangle { color: "#ffffff"; border.color: "#d8dee9"; radius: 6 }
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 4
                    Repeater {
                        objectName: "valueRepeater"
                        model: root.vm && root.vm.hasData ? root.vm.valueRows : []
                        delegate: RowLayout {
                            id: valueRow
                            required property var model
                            Layout.fillWidth: true
                            Label { text: valueRow.model.modelData.key; Layout.fillWidth: true }
                            Label { text: valueRow.model.modelData.value; font.bold: true }
                        }
                    }
                    Label {
                        text: "四级演练"
                        font.bold: true
                        Layout.topMargin: 6
                    }
                    Repeater {
                        objectName: "drillRepeater"
                        model: root.vm && root.vm.hasData ? root.vm.signals : []
                        delegate: Label {
                            id: drillRow
                            required property var model
                            text: "• " + drillRow.model.modelData
                            color: "#455a64"
                            Layout.fillWidth: true
                        }
                    }
                }
            }
        }
    }
}
