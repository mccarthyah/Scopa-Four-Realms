extends SceneTree
## Run with: godot --headless --path . --script tools/test_cirulla_rules.gd
## These exercise the isolated rules helpers, not an integrated game mode.

const C := preload("res://scripts/game/cards.gd")
const T := preload("res://scripts/tables.gd")
const R := preload("res://scripts/game/cirulla_rules.gd")


var failures := 0


func check(condition: bool) -> void:
	if not condition:
		failures += 1
		printerr("Cirulla rule check failed")


func _init() -> void:
	var ace := C.make(1, T.FORGE)
	var two := C.make(2, T.FORGE)
	var three := C.make(3, T.FORGE)
	var four := C.make(4, T.FORGE)
	var five := C.make(5, T.GROVE)
	var six := C.make(6, T.HORDE)
	var seven := C.make(7, T.FORGE)
	var wild := C.make(7, T.GROVE)
	var ten := C.make(10, T.CROWN)
	check(R.capture_groups([five, two, three, ten], C.make(5, T.CROWN)).has([five]))
	check(R.capture_groups([five, two, three, ten], C.make(5, T.CROWN)).has([two, three]))
	check(R.capture_groups([five, two, three, ten], C.make(5, T.CROWN)).has([ten]))
	check(R.capture_groups([two, three], ace).has([two, three]))
	var with_ace := R.capture_groups([ace, five, six, three], C.make(1, T.CROWN))
	check(with_ace.has([ace]))
	check(with_ace.has([five, six, three]))
	check(not with_ace.has([ace, five, six, three]))
	check(R.declaration([ace, two, five]) == 3)
	check(R.declaration([wild, C.make(4, T.CROWN), four]) == 10)
	check(R.declaration([wild, two, three]) == 3)
	check(R.declaration([six, seven, ten]) == 0)
	check(R.invalid_initial_table([ace, C.make(1, T.GROVE), two, three]))
	check(R.table_bonus([wild, five, six, C.make(9, T.CROWN)]) == 2)
	check(R.coin_bonuses([ace, two, three, four]).piccola == 4)
	check(R.coin_bonuses([ace, two, four]).piccola == 0)
	check(R.primiera([ace, two, three, four]) == 0)
	if failures == 0:
		print("Cirulla rule helper checks passed")
	quit(1 if failures else 0)
