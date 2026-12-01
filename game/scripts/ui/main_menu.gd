extends Control
## Presentation only. No world truth or gameplay state is loaded into the menu.

var status_label: Label
var example_button: Button
var creator_button: Button
var details: AcceptDialog
var mystery_picker: OptionButton
var seed_input: SpinBox

func _ready() -> void:
	var margin := MarginContainer.new()
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for side in ["left", "top", "right", "bottom"]:
		margin.add_theme_constant_override("margin_" + side, 56)
	add_child(margin)
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 20)
	margin.add_child(column)
	add_label(column, "A U T O C I N E M A   /   DEVELOPMENT BUILD", 16, Color("7abcb8"))
	var spacer := Control.new()
	spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL
	column.add_child(spacer)
	add_label(column, "Every story leaves a trace.", 42, Color("e7e5dd"))
	add_label(column, "Follow the paper trail through a fogbound coastal town.", 20, Color("a6b5bd"))
	var current_title: String = Bridge.view.get("world_title", OS.get_environment("AUTOCINEMA_WORLD_TITLE"))
	var current_logline: String = Bridge.view.get("world_logline", OS.get_environment("AUTOCINEMA_LOGLINE"))
	add_label(column, current_title if not current_title.is_empty() else "BLACKWATER HARBOR / THE KEEPER'S LIGHT", 18, Color("d1b681"))
	add_label(column, current_logline if not current_logline.is_empty() else "A lighthouse glows twenty years after its keeper vanished.", 18, Color("a6b5bd"))
	var generator_row := HBoxContainer.new()
	generator_row.add_theme_constant_override("separation", 16)
	column.add_child(generator_row)
	mystery_picker = OptionButton.new()
	mystery_picker.custom_minimum_size = Vector2(460, 44)
	mystery_picker.add_item("Current mystery")
	mystery_picker.set_item_metadata(0, "")
	mystery_picker.add_item("Original reference mystery")
	mystery_picker.set_item_metadata(1, "reference")
	var templates: Variant = JSON.parse_string(OS.get_environment("AUTOCINEMA_MYSTERIES") if OS.has_environment("AUTOCINEMA_MYSTERIES") else "[]")
	if templates is Array:
		for template in templates:
			mystery_picker.add_item(template.title)
			mystery_picker.set_item_metadata(mystery_picker.item_count - 1, template.id)
	generator_row.add_child(mystery_picker)
	var seed_label := add_label(generator_row, "Seed", 18, Color("a6b5bd"))
	seed_label.autowrap_mode = TextServer.AUTOWRAP_OFF
	seed_label.custom_minimum_size = Vector2(50, 44)
	seed_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	seed_input = SpinBox.new()
	seed_input.min_value = 0
	seed_input.max_value = 2147483647
	seed_input.value = Bridge.view.get("world_seed", 1042)
	seed_input.custom_minimum_size = Vector2(150, 44)
	generator_row.add_child(seed_input)
	var buttons := HBoxContainer.new()
	buttons.add_theme_constant_override("separation", 16)
	column.add_child(buttons)
	example_button = Button.new()
	example_button.text = "About the reference mystery"
	example_button.custom_minimum_size = Vector2(300, 52)
	example_button.pressed.connect(_show_example)
	buttons.add_child(example_button)
	var play_button := Button.new()
	play_button.text = "New mystery"
	play_button.custom_minimum_size = Vector2(160, 52)
	play_button.pressed.connect(_start.bind(false))
	buttons.add_child(play_button)
	var resume_button := Button.new()
	resume_button.text = "Continue"
	resume_button.custom_minimum_size = Vector2(140, 52)
	resume_button.pressed.connect(_start.bind(true))
	buttons.add_child(resume_button)
	creator_button = Button.new()
	creator_button.text = "Create a story"
	creator_button.custom_minimum_size = Vector2(170, 52)
	creator_button.pressed.connect(func() -> void: get_tree().change_scene_to_file("res://scenes/app/Creator.tscn"))
	buttons.add_child(creator_button)
	var quit_button := Button.new()
	quit_button.text = "Quit"
	quit_button.custom_minimum_size = Vector2(100, 52)
	quit_button.pressed.connect(func() -> void: get_tree().quit())
	buttons.add_child(quit_button)
	status_label = add_label(column, "Explore Blackwater Harbor. Gather evidence. Decide how the story ends.", 16, Color("a6b5bd"))
	details = AcceptDialog.new()
	details.title = "Blackwater Harbor - reference world"
	details.dialog_text = "Five locations. Three characters. A mystery built around evidence.\n\nWASD to move, mouse to look, E to interact.\nJ opens the journal, I opens inventory, F toggles the torch.\nShift walks faster. Esc opens pause and comfort settings."
	add_child(details)
	example_button.grab_focus()

func add_label(parent: Node, text: String, font_size: int, color: Color) -> Label:
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", color)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	parent.add_child(label)
	return label

func _show_example() -> void:
	details.popup_centered(Vector2i(620, 220))

func _start(resume_game: bool) -> void:
	if Bridge.busy:
		return
	status_label.text = "Preparing and checking the investigation..."
	var request := {"resume": resume_game}
	var selected: String = mystery_picker.get_item_metadata(mystery_picker.selected)
	if not resume_game and not selected.is_empty():
		request["template"] = selected
		request["seed"] = int(seed_input.value)
	var response: Dictionary = await Bridge.call_api("/start", request)
	if response.has("error"):
		status_label.text = response.error
		return
	Bridge.view = response
	get_tree().change_scene_to_file("res://scenes/app/Game.tscn")
