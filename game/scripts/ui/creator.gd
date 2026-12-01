extends Control
## Creator preview contains public story details only; generation runs in the sidecar.
var premise: TextEdit
var seed_input: SpinBox
var tone_picker: OptionButton
var status_label: Label
var preview_title: Label
var preview_text: Label
var progress_text: Label
var generate_button: Button
var build_button: Button
var cancel_button: Button
var retry_button: Button
var play_button: Button
var job: Dictionary = {}
var polling := false
var poll_elapsed := 0.0
var action_pending := false
var request_id := ""
var retry_request_id := ""

func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	var background := ColorRect.new()
	background.color = Color("101d26")
	background.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(background)
	var margin := MarginContainer.new()
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for side in ["left", "top", "right", "bottom"]:
		margin.add_theme_constant_override("margin_" + side, 40)
	add_child(margin)
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 16)
	margin.add_child(column)
	label(column, "A U T O C I N E M A   /   STORY STUDIO", 16, Color("7abcb8"))
	label(column, "A town. A secret. Your story.", 34, Color("efe8d7"))
	label(column, "Begin with something that doesn't add up. Review the outline before building your investigation.", 17)
	var columns := HBoxContainer.new()
	columns.add_theme_constant_override("separation", 28)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	column.add_child(columns)
	var left := VBoxContainer.new()
	left.custom_minimum_size.x = 420
	left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	left.size_flags_stretch_ratio = 0.85
	left.add_theme_constant_override("separation", 12)
	columns.add_child(left)
	label(left, "THE PREMISE", 15, Color("d1b681"))
	premise = TextEdit.new()
	premise.custom_minimum_size.y = 138
	premise.size_flags_vertical = Control.SIZE_EXPAND_FILL
	premise.wrap_mode = TextEdit.LINE_WRAPPING_BOUNDARY
	premise.placeholder_text = "A ferry arrives with an empty wheelhouse and a freshly signed logbook..."
	premise.add_theme_font_size_override("font_size", 18)
	premise.text_changed.connect(func() -> void: request_id = ""; refresh_buttons())
	left.add_child(premise)
	var options := HBoxContainer.new()
	options.add_theme_constant_override("separation", 12)
	left.add_child(options)
	tone_picker = OptionButton.new()
	for tone in ["Grounded cinematic", "Quiet suspense", "Coastal noir"]:
		tone_picker.add_item(tone)
	tone_picker.custom_minimum_size = Vector2(220, 40)
	tone_picker.item_selected.connect(func(_index: int) -> void: request_id = "")
	options.add_child(tone_picker)
	seed_input = SpinBox.new()
	seed_input.min_value = 0
	seed_input.max_value = 2147483647
	seed_input.value = 1042
	seed_input.prefix = "Seed "
	seed_input.custom_minimum_size = Vector2(180, 40)
	seed_input.value_changed.connect(func(_value: float) -> void: request_id = "")
	options.add_child(seed_input)
	generate_button = button(left, "Draft an outline", _generate)
	label(left, "Five coastal locations. Three characters. Four clues. Two ways to end the investigation.", 16)
	label(left, "Uses your local Ollama model. First generation may take a few minutes. Existing mysteries remain available from the menu.", 14, Color("91a6ae"))
	var panel := PanelContainer.new()
	panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var style := StyleBoxFlat.new()
	style.bg_color = Color("192c36")
	style.content_margin_left = 24
	style.content_margin_right = 24
	style.content_margin_top = 22
	style.content_margin_bottom = 22
	style.set_corner_radius_all(8)
	panel.add_theme_stylebox_override("panel", style)
	columns.add_child(panel)
	var right := VBoxContainer.new()
	right.add_theme_constant_override("separation", 14)
	panel.add_child(right)
	label(right, "YOUR INVESTIGATION", 15, Color("7abcb8"))
	preview_title = label(right, "The outline starts here.", 26, Color("efe8d7"))
	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	right.add_child(scroll)
	preview_text = label(scroll, "Describe a grounded mystery around the harbor, tavern, archive or lighthouse. The outline will introduce the town's witnesses without showing their hidden motives.", 18)
	preview_text.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	progress_text = label(right, "1  OUTLINE     /     2  REVIEW     /     3  BUILD     /     4  PLAY", 13, Color("d1b681"))
	var controls := HBoxContainer.new()
	controls.add_theme_constant_override("separation", 10)
	right.add_child(controls)
	build_button = button(controls, "Build this mystery", _compile)
	play_button = button(controls, "Play mystery", _play)
	cancel_button = button(controls, "Cancel", _cancel)
	retry_button = button(controls, "Retry", _retry)
	status_label = label(column, "Ready for your premise. Keep it between 20 and 2,000 characters.", 16)
	button(column, "Back to menu", _back)
	refresh_buttons()
	if not Bridge.creator_job_id.is_empty():
		await _poll()
	elif not Bridge.busy:
		var response: Dictionary = await Bridge.call_api("/creator/jobs")
		if response.has("jobs") and not response.jobs.is_empty():
			accept_job(response.jobs[0])

func label(parent: Node, value: String, size: int, color: Color = Color("b6c5cb")) -> Label:
	var node := Label.new()
	node.text = value
	node.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	node.add_theme_font_size_override("font_size", size)
	node.add_theme_color_override("font_color", color)
	parent.add_child(node)
	return node

func button(parent: Node, value: String, callback: Callable) -> Button:
	var node := Button.new()
	node.text = value
	node.custom_minimum_size.y = 42
	node.pressed.connect(callback)
	parent.add_child(node)
	return node

func _process(delta: float) -> void:
	poll_elapsed += delta
	if poll_elapsed > 0.8 and polling and not Bridge.busy and not action_pending:
		poll_elapsed = 0.0
		_poll()

func refresh_buttons() -> void:
	var state: String = job.get("status", "")
	var active := state in ["QUEUED", "DRAFTING", "BUILDING", "CANCELLING"]
	generate_button.disabled = action_pending or active or premise.text.strip_edges().length() < 20 or premise.text.length() > 2000
	build_button.visible = state == "AWAITING_REVIEW"
	play_button.visible = state == "READY"
	retry_button.visible = state in ["FAILED", "CANCELLED"]
	cancel_button.visible = active or state == "AWAITING_REVIEW"
	cancel_button.disabled = action_pending or state == "CANCELLING"
	for control in [build_button, play_button, retry_button]:
		control.disabled = action_pending
	premise.editable = not active
	tone_picker.disabled = active
	seed_input.editable = not active

func accept_job(value: Dictionary) -> void:
	if job.get("job_id", "") != value.job_id:
		retry_request_id = ""
	job = value
	Bridge.creator_job_id = str(job.job_id)
	polling = job.status in ["QUEUED", "DRAFTING", "BUILDING", "CANCELLING"]
	if premise.text.is_empty():
		premise.text = job.request.premise
		seed_input.value = job.request.seed
		var tones := ["grounded cinematic", "quiet suspense", "coastal noir"]
		tone_picker.select(maxi(0, tones.find(job.request.tone)))
	var outline: Variant = job.get("preview")
	if outline is Dictionary:
		preview_title.text = outline.title
		preview_text.text = outline.logline + "\n\nPeople you will meet\n" + ", ".join(outline.characters) + "\n\n" + outline.scope
		if not outline.limitations.is_empty():
			preview_text.text += "\n\nScope notes\n" + "\n".join(outline.limitations)
	else:
		preview_title.text = "Finding the story..." if polling else "Your next investigation"
		preview_text.text = "The outline will appear here when it is ready."
	var messages := {"QUEUED": "Waiting to begin...", "DRAFTING": "Writing the outline...", "AWAITING_REVIEW": "Review your outline. Build it when you're ready.", "BUILDING": "Building and checking the investigation...", "CANCELLING": "Cancelling the current attempt...", "CANCELLED": "Generation cancelled. You can retry or start a new premise.", "READY": "Your mystery is ready to play.", "FAILED": "This attempt could not finish."}
	status_label.text = messages.get(job.status, "Checking progress...")
	if job.get("error") is Dictionary:
		status_label.text = str(job.error.message)
	var events: Array = job.get("events", [])
	progress_text.text = str(messages.get(job.status, "Checking progress..."))
	if not events.is_empty():
		progress_text.text = events[-1].message
	refresh_buttons()

func _send(path: String, body: Dictionary) -> void:
	if Bridge.busy or action_pending:
		return
	action_pending = true
	refresh_buttons()
	var response: Dictionary = await Bridge.call_api(path, body)
	action_pending = false
	if not is_inside_tree():
		return
	if response.has("job_id"):
		accept_job(response)
	else:
		status_label.text = str(response.get("error", "Request could not finish. Try again."))
	refresh_buttons()

func _generate() -> void:
	if request_id.is_empty():
		request_id = Crypto.new().generate_random_bytes(16).hex_encode()
	await _send("/creator/jobs", {"request_id": request_id, "premise": premise.text.strip_edges(), "seed": int(seed_input.value), "tone": tone_picker.get_item_text(tone_picker.selected).to_lower()})

func _compile() -> void:
	await _send("/creator/jobs/" + Bridge.creator_job_id + "/compile", {})

func _cancel() -> void:
	await _send("/creator/jobs/" + Bridge.creator_job_id + "/cancel", {})

func _retry() -> void:
	if retry_request_id.is_empty():
		retry_request_id = Crypto.new().generate_random_bytes(16).hex_encode()
	await _send("/creator/jobs/" + Bridge.creator_job_id + "/retry", {"request_id": retry_request_id})

func _poll() -> void:
	if Bridge.busy or Bridge.creator_job_id.is_empty():
		return
	var response: Dictionary = await Bridge.call_api("/creator/jobs/" + Bridge.creator_job_id)
	if not is_inside_tree():
		return
	if response.has("job_id"):
		accept_job(response)
	else:
		status_label.text = str(response.get("error", "Could not check progress."))

func _play() -> void:
	if Bridge.busy or action_pending:
		return
	action_pending = true
	refresh_buttons()
	var response: Dictionary = await Bridge.call_api("/start", {"resume": false, "build_id": job.build_id})
	action_pending = false
	if not is_inside_tree():
		return
	if response.has("error"):
		status_label.text = response.error
		refresh_buttons()
		return
	Bridge.view = response
	get_tree().change_scene_to_file("res://scenes/app/Game.tscn")

func _back() -> void:
	if Bridge.busy or action_pending:
		status_label.text = "Finishing this request..."
		return
	get_tree().change_scene_to_file("res://scenes/app/MainMenu.tscn")
