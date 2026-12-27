extends Node

const ID := "local.field_kit_demo"


func activate(_app: Node, host: Node) -> void:
    host.add_hook(ID, &"walking_path_drawn", _on_walking_path)
    print("Field Kit Source Demo enabled")


func deactivate() -> void:
    # The host unregisters this extension's hooks during deactivation.
    print("Field Kit Source Demo disabled")


func _on_walking_path(points: PackedVector2Array) -> void:
    print("Field Kit Source Demo received %d walking points" % points.size())
