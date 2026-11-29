extends Node
## Game Center achievements, via the GameCenterKit GDExtension in addons/gamecenter.
##
## Two things have to be true for this to do anything, and both live outside this
## script:
##   1. the build must contain the GDExtension (iOS, and macOS for editor testing),
##   2. the iOS export preset must set `entitlements/game_center=true`, which is
##      what writes `com.apple.developer.game-center` into the app's entitlements.
## On every other platform the `GameCenterKit` singleton does not exist and every
## call below is inert. See docs/GAME_CENTER.md.
##
## The singleton is resolved at runtime and never preloaded, so the game still runs
## on desktop, Android and web with the add-on absent entirely.

## Apple's limit for a single achievement identifier.
const ID_MAX := 100
## Achievements here are one-shot, so progress is always "complete".
const COMPLETE := 100.0
## How long to wait for authentication before giving up for this session.
const AUTH_TIMEOUT := 8.0

## Achievement ids in one place, so App Store Connect and the code cannot drift.
## Case-sensitive; must match App Store Connect exactly.
const FIRST_WIN := "top.velocedigital.scopafourrealms.first_win"

var _gc: Object = null          ## the singleton, or null when unavailable
var _auth_wait: float = 0.0
var _authed := false
var _given_up := false
var _queue: Array[String] = []  ## ids waiting on authentication
var _sent: Dictionary = {}      ## id -> true, so a session never re-sends
var _reported: Dictionary = {}  ## id -> true, once GameKit confirms


func _ready() -> void:
	_gc = _resolve()
	if _gc == null:
		return
	# Signals are how GameCenterKit answers: it never blocks, and it does not
	# expose a pollable queue the way the old .gdip plugin did.
	_connect("authenticated", _on_authenticated)
	_connect("achievement_reported", _on_achievement_reported)
	if _gc.has_method("is_authenticated") and bool(_gc.call("is_authenticated")):
		_authed = true
		_flush()
	else:
		_authenticate()


func _process(delta: float) -> void:
	if _gc == null or _authed or _given_up:
		return
	# Belt and braces: authentication can also arrive without the signal firing
	# (for example if the player signs in from Settings mid-session).
	if _gc.has_method("is_authenticated") and bool(_gc.call("is_authenticated")):
		_authed = true
		_flush()
		return
	_auth_wait += delta
	if _auth_wait >= AUTH_TIMEOUT:
		# Simulator, no signed-in player, Game Center unreachable. Stop asking.
		# Gameplay must never depend on this, so fail silently.
		_give_up()


## Is Game Center usable right now? False on every non-iOS build.
func available() -> bool:
	return _gc != null and not _given_up


## Award an achievement to 100%. Safe before authentication and safe to call
## repeatedly: the id waits in a queue until a player exists, then is sent once.
func award(id: String) -> void:
	if id.is_empty() or id.length() > ID_MAX:
		push_warning("GameCenter: ignoring unusable achievement id %r" % id)
		return
	if _gc == null or _given_up:
		# No GameCenterKit in this build, or we already gave up for this session.
		# Do not accumulate ids nobody will ever read.
		return
	if _sent.has(id) or _queue.has(id):
		return
	if not _authed:
		_queue.append(id)
		return
	_send(id)


## Convenience: award only when a condition already known to the caller is true.
## main.gd uses this to replay wins the profile recorded before this shipped.
func award_if(earned: bool, id: String) -> void:
	if earned:
		award(id)


func _authenticate() -> void:
	if _gc != null and _gc.has_method("authenticate"):
		_gc.call("authenticate")


func _flush() -> void:
	if not _authed:
		return
	var pending := _queue.duplicate()
	_queue.clear()
	for id in pending:
		_send(id)


func _send(id: String) -> void:
	if _gc == null or _given_up:
		return
	if not _gc.has_method("report_achievement"):
		return
	_sent[id] = true
	# GameKit draws its own completion banner on iOS; the game does not duplicate
	# it, so there is nothing to style here.
	_gc.call("report_achievement", id, COMPLETE)


func _give_up() -> void:
	_given_up = true
	set_process(false)


func _on_authenticated(ok: bool, error: String) -> void:
	if ok:
		_authed = true
		_flush()
		return
	# The player declined, has no account, or is offline. Not an error worth
	# interrupting a game over; the achievement simply stays unawarded.
	if error != "":
		push_warning("GameCenter: authentication failed (%s)" % error)
	_give_up()


func _on_achievement_reported(ok: bool, id: String, error: String) -> void:
	if ok:
		_reported[id] = true
		return
	# Usually means the id does not exist in App Store Connect yet. That is a
	# setup problem to fix there, not something to retry in a loop at runtime.
	push_warning("GameCenter: achievement %r rejected (%s)" % [id, error])


func _connect(signal_name: String, target: Callable) -> void:
	if _gc != null and _gc.has_signal(signal_name) and not _gc.is_connected(signal_name, target):
		_gc.connect(signal_name, target)


func _resolve() -> Object:
	# Name-based: absent on every platform that has no GameCenterKit library, so
	# this is the whole platform check — there is no OS.get_name() branch to get
	# wrong, and the editor reports it as absent too.
	if Engine.has_singleton("GameCenterKit"):
		return Engine.get_singleton("GameCenterKit")
	return null
