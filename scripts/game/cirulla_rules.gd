extends RefCounted
## Pure Cirulla rules helpers used by the duel engine.

const C := preload("res://scripts/game/cards.gd")
const T := preload("res://scripts/tables.gd")

# Forge = coins/diamonds; Grove = cups/hearts in the themed deck.
const WILD := 7 * 4 - 4 + T.GROVE
const COINS := T.FORGE


## A played wild card always has its ordinary value of seven.
static func capture_groups(table: Array, played: int) -> Array:
	var value := C.rank(played)
	var result: Array = []
	if value == 1:
		var has_ace := false
		for c in table:
			if C.rank(c) == 1:
				has_ace = true
				result.append([c])
		if not has_ace and not table.is_empty():
			result.append(table.duplicate())
	else:
		for c in table:
			if C.rank(c) == value:
				result.append([c])
		C._sum_groups(table, value, 0, [], result, 2)
	C._sum_groups(table, 15 - value, 0, [], result, 1)
	var unique: Array = []
	var seen := {}
	for group in result:
		var key := C._key(group)
		if not seen.has(key):
			seen[key] = true
			unique.append(group)
	return unique


## Return the best declaration bonus for a fresh three-card hand.
static func declaration(hand: Array) -> int:
	if hand.size() != 3:
		return 0
	var normal_ranks: Array = []
	var wild := false
	for c in hand:
		if c == WILD:
			wild = true
		else:
			normal_ranks.append(C.rank(c))
	if (wild and normal_ranks[0] == normal_ranks[1]) or (not wild and normal_ranks[0] == normal_ranks[1] and normal_ranks[1] == normal_ranks[2]):
		return 10
	var total := 1 if wild else 0
	for rank in normal_ranks:
		total += rank
	return 3 if total <= 9 else 0


## Best initial-table bonus, with the wild used only for this calculation.
static func table_bonus(table: Array) -> int:
	if table.size() != 4:
		return 0
	var total := 0
	var wild := false
	for c in table:
		if c == WILD:
			wild = true
		else:
			total += C.rank(c)
	for target in [30, 15]:
		if (wild and target - total >= 1 and target - total <= 10) or (not wild and total == target):
			return 2 if target == 30 else 1
	return 0


static func invalid_initial_table(table: Array) -> bool:
	var aces := 0
	for c in table:
		if C.rank(c) == 1:
			aces += 1
	return aces >= 2


## La Piccola and La Grande are based on cards in the captured pile, not the
## order in which they were captured. Cappotto is reported separately.
static func coin_bonuses(pile: Array) -> Dictionary:
	var ranks := {}
	for c in pile:
		if C.faction(c) == COINS:
			ranks[C.rank(c)] = true
	var piccola := 0
	if ranks.has(1) and ranks.has(2) and ranks.has(3):
		piccola = 3
		for rank in [4, 5, 6]:
			if not ranks.has(rank):
				break
			piccola += 1
	var grande := 5 if ranks.has(8) and ranks.has(9) and ranks.has(10) else 0
	return {"piccola": piccola, "grande": grande, "cappotto": ranks.size() == 10}


## Zero signals an ineligible hand; all valid complete Primieras exceed zero.
static func primiera(pile: Array) -> int:
	var best := [0, 0, 0, 0]
	for c in pile:
		var suit := C.faction(c)
		best[suit] = maxi(best[suit], C.primiera(c))
	var total := 0
	for value in best:
		if value == 0:
			return 0
		total += value
	return total
