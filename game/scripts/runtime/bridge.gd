extends Node
var view: Dictionary = {}
var creator_job_id := ""
var busy := false
var http: HTTPRequest

func _ready() -> void:
	http = HTTPRequest.new()
	http.timeout = 8.0
	add_child(http)

func call_api(path: String, body: Variant = null) -> Dictionary:
	if busy:
		return {"error": "Please wait for the current action."}
	var port := OS.get_environment("AUTOCINEMA_PORT")
	var token := OS.get_environment("AUTOCINEMA_TOKEN")
	if not port.is_valid_int() or token.is_empty():
		return {"error": "Launch with Play 3D.cmd to start the local game engine."}
	busy = true
	var headers := PackedStringArray(["Content-Type: application/json", "Authorization: Bearer " + token])
	var method := HTTPClient.METHOD_GET if body == null else HTTPClient.METHOD_POST
	var error := http.request("http://127.0.0.1:" + port + path, headers, method, "" if body == null else JSON.stringify(body))
	if error != OK:
		busy = false
		return {"error": "Local engine is unavailable. Restart the game launcher."}
	var reply: Array = await http.request_completed
	busy = false
	if reply[0] != HTTPRequest.RESULT_SUCCESS:
		return {"error": "Connection interrupted. Progress already accepted by the engine is saved."}
	var data: Variant = JSON.parse_string(reply[3].get_string_from_utf8())
	if not data is Dictionary:
		return {"error": "The local engine returned an invalid response."}
	if reply[1] < 200 or reply[1] >= 300:
		return {"error": str(data.get("detail", "The request could not be completed."))}
	return data
