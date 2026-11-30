extends SceneTree
## Integration checks: godot --headless --path . --script tools/test_cirulla_game.gd

const T := preload("res://scripts/tables.gd")
const C := preload("res://scripts/game/cards.gd")
const Rules := preload("res://scripts/game/cirulla_rules.gd")
const D := preload("res://scripts/game/duel.gd")
const AI := preload("res://scripts/game/ai.gd")

var failures := 0


func check(condition: bool, description: String) -> void:
	if not condition:
		failures += 1
		printerr("FAIL: " + description)


func _init() -> void:
	for seed_value in range(200):
		var d = D.new({"mode": T.Mode.CIRULLA, "seed": seed_value})
		check(not Rules.invalid_initial_table(d.table), "invalid initial table")
		check(not d.oaths_enabled and d.quests.is_empty(), "Cirulla disables Oaths and quests")
		check(D.valid_save({"state": d.to_dict()}), "new Cirulla save validates")
		for who in range(2):
			check(d.cirulla_revealed[who] == (Rules.declaration(d.hands[who]) > 0), "declared hand is revealed")
	var original = D.new({"mode": T.Mode.CIRULLA, "seed": 17})
	var state: Dictionary = JSON.parse_string(JSON.stringify(original.to_dict()))
	var restored = D.new({"mode": T.Mode.CIRULLA, "seed": 999})
	restored.from_dict(state)
	check(restored.cirulla_revealed == original.cirulla_revealed, "declared hands survive save and resume")
	check(restored.to_dict() == original.to_dict(), "Cirulla save round trip")
	var d = D.new({"mode": T.Mode.CIRULLA, "seed": 42})
	d.captured = [[C.make(1, T.FORGE), C.make(2, T.FORGE), C.make(3, T.FORGE),
		C.make(8, T.FORGE), C.make(9, T.FORGE), C.make(10, T.FORGE)], []]
	d.scopa_count = [3, 0]
	var score: Dictionary = d.score_hand()
	check(score.piccola == [3, 0] and score.grande == [5, 0], "coin sequences scored")
	check(score.banner == -1, "missing suits cannot win primiera")
	check(score.points == [13, 0], "category and bonus point total")
	d.renown = [51, 51]
	check(not d._match_finished(), "tie at 51 continues")
	d.renown = [52, 51]
	check(d._match_finished() and d.winner() == 0, "higher score wins at 51")
	d.captured[1] = []
	for rank in range(1, 11):
		d.captured[1].append(C.make(rank, T.FORGE))
	d.renown = [100, 0]
	check(d._match_finished() and d.winner() == 1, "cappotto beats the score")
	for seed_value in range(5):
		var game = D.new({"mode": T.Mode.CIRULLA, "seed": seed_value})
		var moves := 0
		while not game.match_over and moves < 1000:
			if game.hand_over:
				game.next_hand()
			else:
				var who: int = game.turn
				var move: Dictionary = AI.choose_move(game, who)
				check(not move.is_empty(), "AI has a legal move")
				if move.is_empty():
					break
				game.play(who, move.card, move.group)
				check(D.valid_save({"state": game.to_dict()}), "save after move")
				moves += 1
		check(game.match_over, "complete Cirulla game terminates")
	if failures == 0:
		print("Cirulla integration checks passed")
	quit(1 if failures else 0)
