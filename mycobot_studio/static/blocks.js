/* Custom myCobot blocks + Python generators + toolbox (myBlockly-style). */
(function () {
  const C = { robot: 15, motion: 210, read: 160, tool: 300, vision: 120, time: 60 };
  const JOINTS = [["J1", "1"], ["J2", "2"], ["J3", "3"], ["J4", "4"], ["J5", "5"], ["J6", "6"]];
  const AXES = [["X", "1"], ["Y", "2"], ["Z", "3"], ["RX", "4"], ["RY", "5"], ["RZ", "6"]];
  const MODES = [["colour", "color"], ["shape", "shape"], ["YOLOv5", "yolov5"], ["QR / ArUco id", "qr"], ["picture card", "image"]];
  const LANGS = [["English (offline)", "en"], ["Twi (offline)", "tw"], ["Ewe (GhanaNLP)", "ee"], ["Ga (GhanaNLP)", "gaa"], ["Dagbani (GhanaNLP)", "dag"], ["Hausa (GhanaNLP)", "ha"]];
  const num = (name) => ({ type: "input_value", name, check: "Number" });

  Blockly.defineBlocksWithJsonArray([
    // ---- Robot
    { type: "mc_power", message0: "robot %1",
      args0: [{ type: "field_dropdown", name: "ACTION", options: [["power on", "power_on"], ["power off", "power_off"], ["release all servos (free move)", "release_all_servos"], ["stop moving", "stop"]] }],
      previousStatement: null, nextStatement: null, colour: C.robot, tooltip: "Power / servo control" },
    { type: "mc_led", message0: "set LED  R %1 G %2 B %3", args0: [num("R"), num("G"), num("B")],
      inputsInline: true, previousStatement: null, nextStatement: null, colour: C.robot, tooltip: "Atom LED colour 0-255" },
    // ---- Motion
    { type: "mc_send_angles", message0: "move joints  J1 %1 J2 %2 J3 %3 J4 %4 J5 %5 J6 %6 %7 speed %8 wait until there %9",
      args0: [num("J1"), num("J2"), num("J3"), num("J4"), num("J5"), num("J6"), { type: "input_dummy" }, num("SPEED"), { type: "field_checkbox", name: "WAIT", checked: true }],
      inputsInline: true, previousStatement: null, nextStatement: null, colour: C.motion, tooltip: "Move all six joints (degrees)" },
    { type: "mc_send_angle", message0: "move joint %1 to %2 ° speed %3",
      args0: [{ type: "field_dropdown", name: "JOINT", options: JOINTS }, num("DEG"), num("SPEED")],
      inputsInline: true, previousStatement: null, nextStatement: null, colour: C.motion },
    { type: "mc_send_coords", message0: "move to  X %1 Y %2 Z %3 RX %4 RY %5 RZ %6 %7 speed %8 path %9 wait until there %10",
      args0: [num("X"), num("Y"), num("Z"), num("RX"), num("RY"), num("RZ"), { type: "input_dummy" }, num("SPEED"),
        { type: "field_dropdown", name: "MODE", options: [["linear", "1"], ["angular", "0"]] }, { type: "field_checkbox", name: "WAIT", checked: true }],
      inputsInline: true, previousStatement: null, nextStatement: null, colour: C.motion, tooltip: "Move the tool to X/Y/Z (mm) and RX/RY/RZ (°)" },
    { type: "mc_send_coord", message0: "move axis %1 to %2 speed %3",
      args0: [{ type: "field_dropdown", name: "AXIS", options: AXES }, num("VAL"), num("SPEED")],
      inputsInline: true, previousStatement: null, nextStatement: null, colour: C.motion },
    { type: "mc_jog_increment", message0: "nudge joint %1 by %2 ° speed %3",
      args0: [{ type: "field_dropdown", name: "JOINT", options: JOINTS }, num("INC"), num("SPEED")],
      inputsInline: true, previousStatement: null, nextStatement: null, colour: C.motion },
    { type: "mc_pose", message0: "go to %1 pose  speed %2",
      args0: [{ type: "field_dropdown", name: "POSE", options: [["zero (all joints 0)", "zero"], ["AiKit observe", "observe"]] }, num("SPEED")],
      inputsInline: true, previousStatement: null, nextStatement: null, colour: C.motion, tooltip: "Observe = arm out of the camera's view, used by the vision samples" },
    { type: "mc_wait_stop", message0: "wait until the arm stops moving", previousStatement: null, nextStatement: null, colour: C.motion },
    // ---- Read
    { type: "mc_get_angles", message0: "joint angles (list)", output: "Array", colour: C.read },
    { type: "mc_get_coords", message0: "tool coords (list)", output: "Array", colour: C.read },
    { type: "mc_get_angle", message0: "angle of %1", args0: [{ type: "field_dropdown", name: "JOINT", options: JOINTS }], output: "Number", colour: C.read },
    { type: "mc_get_coord", message0: "coord %1", args0: [{ type: "field_dropdown", name: "AXIS", options: AXES }], output: "Number", colour: C.read },
    { type: "mc_is_moving", message0: "arm is moving?", output: "Boolean", colour: C.read },
    { type: "mc_basic_input", message0: "read base pin %1", args0: [num("PIN")], output: "Number", colour: C.read },
    // ---- Tool
    { type: "mc_pump", message0: "suction pump %1", args0: [{ type: "field_dropdown", name: "STATE", options: [["on", "on"], ["off", "off"]] }],
      previousStatement: null, nextStatement: null, colour: C.tool, tooltip: "AiKit pump on the M5 base pins 2 & 5" },
    { type: "mc_gripper_state", message0: "gripper %1 speed %2",
      args0: [{ type: "field_dropdown", name: "STATE", options: [["open", "0"], ["close", "1"]] }, num("SPEED")],
      inputsInline: true, previousStatement: null, nextStatement: null, colour: C.tool,
      tooltip: "Opens or closes the gripper with the values of the selected robot (ultraArm: 100 = open, 0 = closed). Leave the speed empty to use the model's own speed." },
    { type: "mc_grip", message0: "tool %1", args0: [{ type: "field_dropdown", name: "STATE", options: [["grip (hold on)", "grip"], ["release (let go)", "release"]] }],
      previousStatement: null, nextStatement: null, colour: C.tool,
      tooltip: "Closes or opens the tool of the selected robot: the suction pump on the 280 M5, the gripper on the myCobot 320 and the ultraArm" },
    { type: "mc_gripper_value", message0: "gripper to %1 % speed %2", args0: [num("VAL"), num("SPEED")],
      inputsInline: true, previousStatement: null, nextStatement: null, colour: C.tool, tooltip: "0 = closed, 100 = open" },
    { type: "mc_basic_output", message0: "set base pin %1 %2",
      args0: [num("PIN"), { type: "field_dropdown", name: "VAL", options: [["high", "1"], ["low", "0"]] }],
      inputsInline: true, previousStatement: null, nextStatement: null, colour: C.tool },
    // ---- Vision
    { type: "vision_pick", message0: "AiKit: pick one object by %1", args0: [{ type: "field_dropdown", name: "MODE", options: MODES }],
      previousStatement: null, nextStatement: null, colour: C.vision, tooltip: "Calibrates on the ArUco markers, finds an object, picks it with the pump and drops it in its zone" },
    { type: "vision_pick_colour", message0: "AiKit: pick the %1 cube into bin %2",
      args0: [{ type: "field_dropdown", name: "COLOUR", options: [["red", "red"], ["green", "green"], ["blue", "blue"], ["yellow", "yellow"], ["cyan", "cyan"]] },
              { type: "field_dropdown", name: "BIN", options: [["by colour", ""], ["A", "A"], ["B", "B"], ["C", "C"], ["D", "D"]] }],
      previousStatement: null, nextStatement: null, colour: C.vision, tooltip: "Colour mode, but only this colour counts; other cubes are ignored" },
    { type: "vision_pick_all", message0: "AiKit: pick all %1 cubes by %2 into bin %3 · lower %4 mm before release",
      args0: [{ type: "field_dropdown", name: "COLOUR", options: [["any", ""], ["red", "red"], ["green", "green"], ["blue", "blue"], ["yellow", "yellow"], ["cyan", "cyan"]] },
              { type: "field_dropdown", name: "MODE", options: [["colour", "color"], ["shape", "shape"]] },
              { type: "field_dropdown", name: "BIN", options: [["by colour / shape", ""], ["A", "A"], ["B", "B"], ["C", "C"], ["D", "D"]] },
              { type: "field_number", name: "DROP_LOWER_MM", value: 55, min: 0, max: 55, precision: 1 }],
      previousStatement: null, nextStatement: null, colour: C.vision,
      tooltip: "Keeps picking until no matching cube has been seen for 6 seconds. Shape mode ignores the colour filter. Before letting go the arm lowers into the bin: to the release height taught in the AiKit vision panel, or by this many mm when none is taught." },
    { type: "vision_start", message0: "AiKit: start auto picking by %1", args0: [{ type: "field_dropdown", name: "MODE", options: MODES }],
      previousStatement: null, nextStatement: null, colour: C.vision },
    { type: "vision_pick_all_shape", message0: "AiKit: pick all %1 cards by shape into bin %2",
      args0: [{ type: "field_dropdown", name: "SHAPE", options: [["any", ""], ["circle", "circle"], ["square", "square"], ["triangle", "triangle"], ["rectangle", "rectangle"]] },
              { type: "field_dropdown", name: "BIN", options: [["by shape", ""], ["A", "A"], ["B", "B"], ["C", "C"], ["D", "D"]] }],
      previousStatement: null, nextStatement: null, colour: C.vision,
      tooltip: "Shape recognition on the flat AiKit cards; keeps picking until none is seen for 6 seconds. By shape: circle→D, square→C, rectangle→A, triangle→B" },
    { type: "vision_pick_shape", message0: "AiKit: pick one %1 card into bin %2",
      args0: [{ type: "field_dropdown", name: "SHAPE", options: [["any", ""], ["circle", "circle"], ["square", "square"], ["triangle", "triangle"], ["rectangle", "rectangle"]] },
              { type: "field_dropdown", name: "BIN", options: [["by shape", ""], ["A", "A"], ["B", "B"], ["C", "C"], ["D", "D"]] }],
      previousStatement: null, nextStatement: null, colour: C.vision },
    { type: "vision_pick_all_qr", message0: "AiKit: pick all QR cubes with id / text %1 into bin %2",
      args0: [{ type: "field_input", name: "ID", text: "" },
              { type: "field_dropdown", name: "BIN", options: [["by id (1→A 2→B 3→C 4→D)", ""], ["A", "A"], ["B", "B"], ["C", "C"], ["D", "D"]] }],
      previousStatement: null, nextStatement: null, colour: C.vision,
      tooltip: "ArUco-marker cubes (ids 1-4) and real QR codes; leave the text empty for any. Bin by id/text: 1 or A → A, 2 or B → B, 3 or C → C, 4 or D → D. Keeps picking until none is seen for 6 seconds" },
    { type: "vision_pick_qr", message0: "AiKit: pick one QR cube with id / text %1 into bin %2",
      args0: [{ type: "field_input", name: "ID", text: "" },
              { type: "field_dropdown", name: "BIN", options: [["by id", ""], ["A", "A"], ["B", "B"], ["C", "C"], ["D", "D"]] }],
      previousStatement: null, nextStatement: null, colour: C.vision },
    { type: "vision_pick_all_image", message0: "AiKit: pick all picture cards showing %1 into bin %2",
      args0: [{ type: "field_input", name: "NAME", text: "" },
              { type: "field_dropdown", name: "BIN", options: [["by card type", ""], ["A", "A"], ["B", "B"], ["C", "C"], ["D", "D"]] }],
      previousStatement: null, nextStatement: null, colour: C.vision,
      tooltip: "Recognises the kit's picture cards (models/cards); empty name = any card. Says the card's name before each pick when announcing is on." },
    { type: "vision_pick_image", message0: "AiKit: pick one picture card showing %1 into bin %2",
      args0: [{ type: "field_input", name: "NAME", text: "" },
              { type: "field_dropdown", name: "BIN", options: [["by card type", ""], ["A", "A"], ["B", "B"], ["C", "C"], ["D", "D"]] }],
      previousStatement: null, nextStatement: null, colour: C.vision },
    { type: "vision_learn_card", message0: "AiKit: learn the card in view as %1 for bin %2",
      args0: [{ type: "field_input", name: "NAME", text: "my card" },
              { type: "field_dropdown", name: "BIN", options: [["A", "A"], ["B", "B"], ["C", "C"], ["D", "D"]] }],
      previousStatement: null, nextStatement: null, colour: C.vision,
      tooltip: "Camera only: photographs the single card in the zone and adds it to the known picture cards" },
    { type: "vision_recognise", message0: "recognise %1 with the camera (wait up to %2 s)",
      args0: [{ type: "field_dropdown", name: "MODE", options: [["picture card", "image"], ["colour", "color"], ["shape", "shape"], ["QR / ArUco id", "qr"]] }, num("TIMEOUT")],
      output: "String", colour: C.vision, tooltip: "Camera only, the arm does not move: the name of the first thing seen (card name, colour, shape, qr id/text), or empty text" },
    { type: "speech_say", message0: "say %1", args0: [{ type: "input_value", name: "TEXT" }],
      previousStatement: null, nextStatement: null, colour: C.time, tooltip: "Speaks the text out loud in the current speech language (waits until done)" },
    { type: "speech_language", message0: "speech language %1", args0: [{ type: "field_dropdown", name: "LANG", options: LANGS }],
      previousStatement: null, nextStatement: null, colour: C.time, tooltip: "English (Piper) and Twi (Meta MMS voice) are spoken offline; Ewe, Ga, Dagbani, Hausa go through GhanaNLP (needs the API key in the Speech panel)" },
    { type: "vision_read_qr", message0: "read QR code text (wait up to %1 s)", args0: [num("TIMEOUT")],
      output: "String", colour: C.vision, tooltip: "Decodes the first QR code the camera sees; empty text if none in time. The arm does not move." },
    { type: "open_link", message0: "open %1 in the browser if it is a link", args0: [{ type: "input_value", name: "TEXT" }],
      previousStatement: null, nextStatement: null, colour: C.vision, tooltip: "Opens http(s):// or www. links on this PC; anything else is just printed" },
    { type: "vision_stop", message0: "AiKit: stop vision", previousStatement: null, nextStatement: null, colour: C.vision },
    { type: "vision_last_label", message0: "last detected label", output: "String", colour: C.vision },
    { type: "camera_power", message0: "camera %1", args0: [{ type: "field_dropdown", name: "STATE", options: [["on", "on"], ["off", "off"]] }],
      previousStatement: null, nextStatement: null, colour: C.vision, tooltip: "Open or close the USB camera" },
    { type: "camera_use", message0: "use USB camera # %1", args0: [num("INDEX")],
      previousStatement: null, nextStatement: null, colour: C.vision, tooltip: "Switch to another USB camera (0 = first)" },
    // ---- Time
    { type: "wait_seconds", message0: "wait %1 seconds", args0: [num("SEC")], previousStatement: null, nextStatement: null, colour: C.time },
  ]);

  const G = python.pythonGenerator, O = python.Order;
  const v = (b, g, n, d = "0") => g.valueToCode(b, n, O.NONE) || d;
  const POSES = { zero: "[0, 0, 0, 0, 0, 0]", observe: "HOME_POSE" };

  G.forBlock["mc_power"] = (b) => `mc.${b.getFieldValue("ACTION")}()\n`;
  G.forBlock["mc_led"] = (b, g) => `mc.set_color(int(${v(b, g, "R")}), int(${v(b, g, "G")}), int(${v(b, g, "B")}))\n`;
  G.forBlock["mc_send_angles"] = (b, g) => {
    const a = ["J1", "J2", "J3", "J4", "J5", "J6"].map((n) => v(b, g, n)).join(", ");
    const fn = b.getFieldValue("WAIT") === "TRUE" ? "sync_send_angles" : "send_angles";
    return `mc.${fn}([${a}], int(${v(b, g, "SPEED", "50")}))\n`;
  };
  G.forBlock["mc_send_angle"] = (b, g) => `mc.send_angle(${b.getFieldValue("JOINT")}, ${v(b, g, "DEG")}, int(${v(b, g, "SPEED", "50")}))\n`;
  G.forBlock["mc_send_coords"] = (b, g) => {
    const c = ["X", "Y", "Z", "RX", "RY", "RZ"].map((n) => v(b, g, n)).join(", ");
    const fn = b.getFieldValue("WAIT") === "TRUE" ? "sync_send_coords" : "send_coords";
    return `mc.${fn}([${c}], int(${v(b, g, "SPEED", "50")}), ${b.getFieldValue("MODE")})\n`;
  };
  G.forBlock["mc_send_coord"] = (b, g) => `mc.send_coord(${b.getFieldValue("AXIS")}, ${v(b, g, "VAL")}, int(${v(b, g, "SPEED", "50")}))\n`;
  G.forBlock["mc_jog_increment"] = (b, g) => `mc.jog_increment(${b.getFieldValue("JOINT")}, ${v(b, g, "INC", "5")}, int(${v(b, g, "SPEED", "50")}))\n`;
  G.forBlock["mc_pose"] = (b, g) => `mc.sync_send_angles(${POSES[b.getFieldValue("POSE")]}, int(${v(b, g, "SPEED", "40")}))\n`;
  G.forBlock["mc_wait_stop"] = () => "sleep(0.3)\nwhile mc.is_moving() == 1:\n    sleep(0.1)\n";
  G.forBlock["mc_get_angles"] = () => ["(mc.get_angles() or [0]*6)", O.FUNCTION_CALL];
  G.forBlock["mc_get_coords"] = () => ["(mc.get_coords() or [0]*6)", O.FUNCTION_CALL];
  G.forBlock["mc_get_angle"] = (b) => [`(mc.get_angles() or [0]*6)[${b.getFieldValue("JOINT") - 1}]`, O.MEMBER];
  G.forBlock["mc_get_coord"] = (b) => [`(mc.get_coords() or [0]*6)[${b.getFieldValue("AXIS") - 1}]`, O.MEMBER];
  G.forBlock["mc_is_moving"] = () => ["(mc.is_moving() == 1)", O.RELATIONAL];
  G.forBlock["mc_basic_input"] = (b, g) => [`mc.get_basic_input(int(${v(b, g, "PIN", "1")}))`, O.FUNCTION_CALL];
  G.forBlock["mc_pump"] = (b) => `mc.pump_${b.getFieldValue("STATE")}()\n`;
  G.forBlock["mc_gripper_state"] = (b, g) => {
    const s = g.valueToCode(b, "SPEED", O.NONE);
    const speed = s ? `int(${s})` : "";                 // no speed given: the robot model's own speed
    return `mc.gripper_${b.getFieldValue("STATE") === "0" ? "open" : "close"}(${speed})\n`;
  };
  G.forBlock["mc_grip"] = (b) => `mc.${b.getFieldValue("STATE")}()\n`;
  G.forBlock["mc_gripper_value"] = (b, g) => `mc.set_gripper_value(int(${v(b, g, "VAL", "50")}), int(${v(b, g, "SPEED", "50")}))\n`;
  G.forBlock["mc_basic_output"] = (b, g) => `mc.set_basic_output(int(${v(b, g, "PIN", "1")}), ${b.getFieldValue("VAL")})\n`;
  G.forBlock["vision_pick"] = (b) => `vision.pick('${b.getFieldValue("MODE")}')\n`;
  const pyStr = (s) => (s ? `'${s}'` : "None");
  G.forBlock["vision_pick_colour"] = (b) => `vision.pick('color', '${b.getFieldValue("COLOUR")}', ${pyStr(b.getFieldValue("BIN"))})\n`;
  G.forBlock["vision_pick_all"] = (b) => {
    const mode = b.getFieldValue("MODE");
    const colour = mode === "color" ? b.getFieldValue("COLOUR") : "";
    return `vision.pick_all('${mode}', ${pyStr(colour)}, ${pyStr(b.getFieldValue("BIN"))}, drop_lower_mm=${b.getFieldValue("DROP_LOWER_MM")})\n`;
  };
  G.forBlock["vision_start"] = (b) => `vision.start('${b.getFieldValue("MODE")}')\n`;
  G.forBlock["vision_pick_all_shape"] = (b) => `vision.pick_all('shape', ${pyStr(b.getFieldValue("SHAPE"))}, ${pyStr(b.getFieldValue("BIN"))})\n`;
  G.forBlock["vision_pick_shape"] = (b) => `vision.pick('shape', ${pyStr(b.getFieldValue("SHAPE"))}, ${pyStr(b.getFieldValue("BIN"))})\n`;
  G.forBlock["vision_pick_all_qr"] = (b) => `vision.pick_all('qr', ${pyStr(b.getFieldValue("ID"))}, ${pyStr(b.getFieldValue("BIN"))})\n`;
  G.forBlock["vision_pick_qr"] = (b) => `vision.pick('qr', ${pyStr(b.getFieldValue("ID"))}, ${pyStr(b.getFieldValue("BIN"))})\n`;
  G.forBlock["vision_pick_all_image"] = (b) => `vision.pick_all('image', ${pyStr(b.getFieldValue("NAME"))}, ${pyStr(b.getFieldValue("BIN"))})\n`;
  G.forBlock["vision_pick_image"] = (b) => `vision.pick('image', ${pyStr(b.getFieldValue("NAME"))}, ${pyStr(b.getFieldValue("BIN"))})\n`;
  G.forBlock["vision_learn_card"] = (b) => `vision.learn_card(${pyStr(b.getFieldValue("NAME"))}, '${b.getFieldValue("BIN")}')\n`;
  G.forBlock["vision_recognise"] = (b, g) => [`vision.recognise('${b.getFieldValue("MODE")}', ${v(b, g, "TIMEOUT", "15")})`, O.FUNCTION_CALL];
  G.forBlock["speech_say"] = (b, g) => `say(${g.valueToCode(b, "TEXT", O.NONE) || "''"})\n`;
  G.forBlock["speech_language"] = (b) => `set_language('${b.getFieldValue("LANG")}')\n`;
  G.forBlock["vision_read_qr"] = (b, g) => [`vision.read_qr(${v(b, g, "TIMEOUT", "10")})`, O.FUNCTION_CALL];
  G.forBlock["open_link"] = (b, g) => `open_link(${g.valueToCode(b, "TEXT", O.NONE) || "''"})\n`;
  G.forBlock["vision_stop"] = () => "vision.stop()\n";
  G.forBlock["vision_last_label"] = () => ["vision.last_label()", O.FUNCTION_CALL];
  G.forBlock["camera_power"] = (b) => `vision.camera_${b.getFieldValue("STATE")}()\n`;
  G.forBlock["camera_use"] = (b, g) => `vision.use_camera(int(${v(b, g, "INDEX", "0")}))\n`;
  G.forBlock["wait_seconds"] = (b, g) => `sleep(${v(b, g, "SEC", "1")})\n`;

  // ---- toolbox
  const sh = (n) => ({ shadow: { type: "math_number", fields: { NUM: n } } });
  const blk = (type, inputs) => ({ kind: "block", type, inputs });
  const nums = (names, vals) => Object.fromEntries(names.map((n, i) => [n, sh(vals[i])]));

  window.TOOLBOX = {
    kind: "categoryToolbox",
    contents: [
      { kind: "category", name: "Robot", colour: C.robot, contents: [
        blk("mc_power"), blk("mc_pose", { SPEED: sh(40) }), blk("mc_led", nums(["R", "G", "B"], [0, 255, 0])) ] },
      { kind: "category", name: "Motion", colour: C.motion, contents: [
        blk("mc_send_angles", nums(["J1", "J2", "J3", "J4", "J5", "J6", "SPEED"], [0, 0, 0, 0, 0, 0, 50])),
        blk("mc_send_angle", nums(["DEG", "SPEED"], [0, 50])),
        blk("mc_send_coords", nums(["X", "Y", "Z", "RX", "RY", "RZ", "SPEED"], [150, 0, 200, 180, 0, 0, 50])),
        blk("mc_send_coord", nums(["VAL", "SPEED"], [200, 50])),
        blk("mc_jog_increment", nums(["INC", "SPEED"], [5, 50])),
        blk("mc_wait_stop") ] },
      { kind: "category", name: "Read", colour: C.read, contents: [
        blk("mc_get_angles"), blk("mc_get_coords"), blk("mc_get_angle"), blk("mc_get_coord"), blk("mc_is_moving"),
        blk("mc_basic_input", { PIN: sh(1) }) ] },
      { kind: "category", name: "Tool", colour: C.tool, contents: [
        blk("mc_pump"), blk("mc_grip"), blk("mc_gripper_state", { SPEED: sh(70) }), blk("mc_gripper_value", nums(["VAL", "SPEED"], [50, 70])),
        blk("mc_basic_output", { PIN: sh(2) }) ] },
      { kind: "category", name: "AiKit vision", colour: C.vision, contents: [
        blk("vision_pick"), blk("vision_pick_colour"), blk("vision_pick_all"), blk("vision_pick_shape"), blk("vision_pick_all_shape"), blk("vision_pick_qr"), blk("vision_pick_all_qr"), blk("vision_pick_image"), blk("vision_pick_all_image"),
        blk("vision_learn_card"), blk("vision_recognise", { TIMEOUT: sh(15) }), blk("vision_read_qr", { TIMEOUT: sh(10) }), blk("open_link"), blk("vision_start"), blk("vision_stop"), blk("vision_last_label"),
        blk("camera_power"), blk("camera_use", { INDEX: sh(0) }) ] },
      { kind: "category", name: "Time & speech", colour: C.time, contents: [
        blk("wait_seconds", { SEC: sh(1) }), blk("text_print", { TEXT: { shadow: { type: "text", fields: { TEXT: "hello" } } } }),
        blk("speech_say", { TEXT: { shadow: { type: "text", fields: { TEXT: "hello" } } } }), blk("speech_language") ] },
      { kind: "sep" },
      { kind: "category", name: "Logic", categorystyle: "logic_category", contents: [
        blk("controls_if"), blk("logic_compare"), blk("logic_operation"), blk("logic_negate"), blk("logic_boolean") ] },
      { kind: "category", name: "Loops", categorystyle: "loop_category", contents: [
        blk("controls_repeat_ext", { TIMES: sh(3) }), blk("controls_whileUntil"), blk("controls_for", nums(["FROM", "TO", "BY"], [1, 5, 1])),
        blk("controls_forEach"), blk("controls_flow_statements") ] },
      { kind: "category", name: "Math", categorystyle: "math_category", contents: [
        blk("math_number"), blk("math_arithmetic", nums(["A", "B"], [1, 1])), blk("math_single", { NUM: sh(9) }),
        blk("math_round", { NUM: sh(3.1) }), blk("math_random_int", nums(["FROM", "TO"], [1, 100])) ] },
      { kind: "category", name: "Text", categorystyle: "text_category", contents: [
        blk("text"), blk("text_join"), blk("text_length"), blk("text_print") ] },
      { kind: "category", name: "Lists", categorystyle: "list_category", contents: [
        blk("lists_create_with"), blk("lists_getIndex"), blk("lists_setIndex"), blk("lists_length") ] },
      { kind: "category", name: "Variables", categorystyle: "variable_category", custom: "VARIABLE" },
      { kind: "category", name: "Functions", categorystyle: "procedure_category", custom: "PROCEDURE" },
    ],
  };
  window.toolboxForProfile = (profile) => {
    const toolbox = JSON.parse(JSON.stringify(window.TOOLBOX));
    toolbox.contents = toolbox.contents.filter((category) =>
      category.name !== "AiKit vision" || profile.has_camera);
    const tool = toolbox.contents.find((category) => category.name === "Tool");
    if (tool) tool.contents = tool.contents.filter((block) =>
      block.type !== "mc_pump" || profile.supports_pump).filter((block) =>
      block.type !== "mc_grip" || profile.supports_pump || profile.supports_gripper).filter((block) =>
      block.type !== "mc_gripper_state" || profile.supports_gripper).filter((block) =>
      block.type !== "mc_gripper_value" || profile.end_effectors.gripper?.value_control !== false);
    // The gripper block starts at the speed the selected model uses (320: 100, ultraArm: 500).
    const grip = tool && tool.contents.find((block) => block.type === "mc_gripper_state");
    const speed = profile.end_effectors.gripper?.speed;
    if (grip && speed) grip.inputs.SPEED.shadow.fields.NUM = speed;
    const robot = toolbox.contents.find((category) => category.name === "Robot");
    if (robot && !profile.has_led) robot.contents = robot.contents.filter((block) => block.type !== "mc_led");
    return toolbox;
  };

  // A small starter program for an empty workspace.
  window.STARTER = { blocks: { languageVersion: 0, blocks: [
    { type: "mc_pose", x: 40, y: 40, fields: { POSE: "observe" }, inputs: { SPEED: sh(40) },
      next: { block: { type: "text_print", inputs: { TEXT: { shadow: { type: "text", fields: { TEXT: "ready - put a cube on the AiKit board" } } } },
        next: { block: { type: "vision_pick", fields: { MODE: "color" },
          next: { block: { type: "text_print", inputs: { TEXT: { block: { type: "vision_last_label" } } } } } } } } } } ] } };

  // The same starter for a robot without a camera: motion and the tool only.
  window.STARTER_NO_CAMERA = { blocks: { languageVersion: 0, blocks: [
    { type: "mc_pose", x: 40, y: 40, fields: { POSE: "zero" }, inputs: { SPEED: sh(40) },
      next: { block: { type: "text_print", inputs: { TEXT: { shadow: { type: "text", fields: { TEXT: "ready - this robot has no camera, use the gripper blocks" } } } } } } } ] } };
})();
