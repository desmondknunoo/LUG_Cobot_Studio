# AI_KIT_UI `main.py` — shape recognition and YOLOv5 pick wiring (myCobot 280 M5)

Source: `C:\Users\AiUser1\Desktop\AI_KIT_UI\main.py` (2780 lines, Elephant Robotics AiKit_UI, PyQt5).
Samples compared against: `C:\Users\AiUser1\Desktop\AiKit_280M5_SAMPLES\scripts\{aikit_shape.py, shape_single_loop.py, yolov5_img.py}`.
All `main.py:N` references below are line numbers in that file. Nothing on the Desktop was modified.

Two facts worth stating up front because they affect the rebuild:

- The phrase **"Pick from RAM" does not appear in main.py** (grep for `RAM`/`ram` finds nothing). The nearest thing is the YOLOv5 flow, which after the user presses *Cut* releases the camera and runs detection repeatedly on a **still image saved to disk** (`libraries/res/yolov5_detect.png`), not on live frames. That stored-crop flow is described in section 4.
- There is **no gripper code** in main.py. End-effector control is the suction pump only, via `set_basic_output` on M5 boards (`main.py:2048-2094`).

## 1. Overview of main.py structure (classes, threads, signals)

- One class, `AiKit_APP(AiKit_window, QMainWindow, QWidget)` (`main.py:40`), where `AiKit_window` is the generated `Ui_AiKit_UI` from `libraries/pyqtFile/AiKit_auto.py` (`main.py:21`). All robot, vision and UI logic lives in this one class as methods; no separate worker classes.
- No `QThread` and no custom `pyqtSignal` anywhere. The only Qt slot decorators are the three window-chrome buttons (`main.py:241-273`). All button wiring is plain `clicked.connect(...)` in `__init__` (`main.py:64-85`).
- The camera/detection loop is a **blocking `while self.camera_status:` loop on the GUI thread** inside `show_camera()` (`main.py:759-1338`), kept responsive only by sprinkled `QApplication.processEvents()` calls. `stop_wait(t)` (`main.py:1432-1441`) is a sleep that also pumps the event loop.
- `threading.Thread` appears in `decide_move` (`main.py:1780,1793-1808`), `connect_mycobot` (`main.py:554`) and `get_current_coord_btnClick` (`main.py:2463`). Note the bug at `main.py:1780/1808`: `threading.Thread(target=self.moved(x, y))` *calls* `moved()` immediately and passes its return value (`None`) as target, so **arm motion actually runs synchronously on the GUI thread**; the `.start()` is a no-op. Only `go_zero` and `get_current_coord` are genuinely threaded.
- State is a bag of booleans set by buttons and read by the loop: `camera_status, discern_status, crawl_status, place_status, auto_mode_status, is_pick, yolov5_is_not_pick, is_yolov5_cut_btn_clicked, yolov5_count, img_coord_status, current_coord_status` (`main.py:189-210`). `auto_mode()` (`main.py:2315-2336`) simply sets discern+crawl+place+is_pick true.
- Device support is by string compare on `comboBox_device.currentText()` against eight device names (`main.py:99-101`), with `MyCobot280(port, baud, timeout=0.2)` as the default constructor (`main.py:565`). pymycobot >= 3.6.0 is enforced at import (`main.py:26-37`).
- Algorithm selection is by combo text: `'Color recognition'`, `'Keypoints'`, `'QR code recognition'`, `'yolov5'`, and the `else` branch which is shape recognition (`main.py:770, 885, 995, 1041, 1223`). Each branch re-implements the same ArUco warm-up state machine inline (four near-identical copies).
- Logging: `libraries.log.logfile.MyLogging().logger` (`main.py:47,50`) attaches a StreamHandler and FileHandler to the root logger; the file is literally `libraries/log/logtimestr.txt` (the timestamp variable is never interpolated), appended forever (currently ~1.8 GB on disk). Unhandled startup exceptions are appended to the same file (`main.py:2777`).
- Paths are resolved via `resource_path('libraries')` for PyInstaller compatibility and stored in the module global `libraries_path` (`main.py:2757-2769`); `main.spec` exists for freezing.

## 2. Camera pipeline (open, crop, ArUco calibration, pixel-to-mm)

- Open: `self.cap = cv2.VideoCapture()` (`main.py:63`), then `self.cap.open(int(self.camera_edit.text()))` with the index typed in the UI (`main.py:682`); no resolution set. Frames are converted BGR->RGB -> `QImage(Format_RGB888)` -> `QPixmap` on `show_camera_lab` (repeated pattern, e.g. `main.py:782-787`).
- Frame transform `transform_frame()` (`main.py:1514-1529`): resize 1.5x cubic, then, once ArUco cut params exist (`x1 != x2`), crop `frame[y2*0.78 : y1*1.1, x1*0.84 : x2*1.08]`. (Sample scripts use `0.88 / 1.06` for x; main.py was retuned to `0.84 / 1.08`.) Applied in color, keypoints and shape branches; **not applied in the YOLOv5 branch** (commented out at `main.py:1057, 1117`).
- ArUco detection `get_calculate_params()` (`main.py:1456-1482`): `DICT_6X6_250` dictionary and default params (`main.py:156-158`); requires exactly two markers and rejects if `ids[0] == 1`; returns the two marker centres `(x1, x2, y1, y2)` computed as the mean of the four corners.
- Warm-up state machine (identical in each branch, e.g. shape branch `main.py:1231-1301`): skip the first `_init_ = 20` frames; average 20 marker detections -> `set_cut_params()` (`main.py:1485-1489`) which fixes the crop window; then average 10 more detections -> `set_params(c_x, c_y, ratio)` (`main.py:1492-1495`) with `c_x,c_y` = midpoint of the two markers and `ratio = 220.0 / (|dx| + |dy|)` i.e. the two markers are assumed 220 mm apart in arm space.
- Pixel-to-arm mm `get_position(x, y)` (`main.py:1498-1506`):
  `arm_x = (py - c_y) * ratio + camera_x`, `arm_y = (px - c_x) * ratio + camera_y` (image axes swapped relative to the arm frame). `camera_x/camera_y` come from the per-algorithm offset file (section 6), and `camera_z` is used later as the pick height. This method also updates the "image coordinates" label when enabled.
- A separate intrinsic matrix and distortion vector (`main.py:120-127`) are used **only** by the QR-code branch for `estimatePoseSingleMarkers` (`main.py:1009-1019`); the shape/YOLO paths never use them.

## 3. Shape recognition path

- Entry: the `else` branch of the loop (`main.py:1223-1335`) runs for `'shape recognition'`/`'形状识别'` since those strings are not matched explicitly.
- Detector `shape_detect(img)` (`main.py:1687-1774`): `addWeighted(img, 65.6, img, 0, -8191.5)` contrast stretch -> gray -> erode(2x2, 2 iters) -> dilate(1x1, 2 iters) -> threshold 175 -> Canny(50,100) -> `findContours(RETR_EXTERNAL)`. For each contour with area > 5500 px: `approxPolyDP(0.02*peri)`; vertex count 3 = Triangle (`color=3`), 4 = Square if `minAreaRect` aspect in 0.98..1.03 (`color=1`) else Rectangle (`color=2`), >=5 = Circle (`color=0`). Centre `(x,y)` is taken from `minAreaRect` of the **largest** contour passing a bounding-box size filter (`main.py:1722-1739`), and the shape name is written to the prompt label (`main.py:1766-1769`). Returns pixel `(x,y)` or `None`.
- Detection -> pick: only runs when `discern_status` is true (`main.py:1304`). Each result is converted with `get_position()`; 20 consecutive results are summed and on the 21st, if `crawl_status`, `decide_move(mean_x, mean_y, self.color)` is called (`main.py:1317-1326`).
- `decide_move()` (`main.py:1776-1809`): a stability gate; if the new mean differs from the cached one by more than 5 mm (average of |dx|+|dy| /2) it just caches and returns, otherwise it clears the cache and calls `moved(x, y)`. (The `device == 'yolov5'` check at `main.py:1778` can never be true because `device` is the robot combo, so YOLO goes through the same gate.) The QR branch adds per-device constant offsets (e.g. 280: `x-5, y+145`, `main.py:1799`); shape/YOLO pass `x,y` straight through.
- The detected shape class (`self.color`) is passed to `decide_move` but **`moved()` ignores it**; the destination bin is taken from the BinA-D radio buttons (section 5). In the samples the detected shape selects the bin.

## 4. YOLOv5 path

- Model load happens when the algorithm combo changes to `'yolov5'` in `combox_func_checked()` (`main.py:2284-2297`): `cv2.dnn.readNet(libraries/yolov5File/yolov5s.onnx)` (`main.py:163, 448, 2287`), class names from `libraries/yolov5File/coco.names` (`main.py:2289-2292`), and the *Cut* button is made visible (`cut_yolov5_img_status(True)`, `main.py:2739-2753`). Requires OpenCV 4.
- Constants: 640x640 input, `SCORE_THRESHOLD 0.5`, `NMS_THRESHOLD 0.45`, `CONFIDENCE_THRESHOLD 0.45` (`main.py:172-176`).
- Inference `post_process(input_image)` (`main.py:2659-2732`): `blobFromImage(1/255, 640x640)` -> `net.forward(getUnconnectedOutLayersNames())` -> iterate rows of `outputs[0][0]`, keep rows with objectness > 0.45 and best class score > 0.5, scale boxes back by `image_w/640, image_h/640`, run `cv2.dnn.NMSBoxes` (inside the row loop, so NMS is re-run for every kept row), draw box + centre + `"class:conf"` label. Returns `(cx, cy, annotated_image)` of the **last surviving box** or `None`. There is **no class filtering** (any COCO class is picked) and no handling of multiple objects beyond "last one wins".
- Flow in the loop (`main.py:1041-1222`), i.e. the "stored crop" / what the user calls "Pick from RAM":
  1. Live frames are shown with a prompt to press *Cut* (`main.py:1055-1068`). `cut_yolov5_img()` (`main.py:2734-2737`) just sets `is_yolov5_cut_btn_clicked` and `yolov5_is_not_pick`.
  2. On Cut, `cv2.selectROI("Cut Image", frame)` opens a native OpenCV window (`main.py:1078-1082`); the ROI is written to `libraries/res/yolov5_detect.png`, the camera is **released** (`main.py:1085-1090`), and the crop is scaled into the Qt label.
  3. An inner `while self.yolov5_is_not_pick:` loop (`main.py:1112-1218`) then repeatedly does `cv2.imread(path_img)` on that saved still, runs the same ArUco warm-up (20 + 10 reads of the same file) to get crop/scale params, and once `discern_status` is set calls `post_process(frame)`.
  4. On a detection, `get_position()` converts the centre, the annotated image is displayed, and if `crawl_status` then `decide_move(real_x, real_y, self.color)` is called **every iteration with no 20-sample averaging** (`main.py:1205-1215`). The 5 mm gate in `decide_move` passes on the second iteration because the still never changes.
  5. The inner loop exits when `yolov5_is_not_pick` is cleared: by Place finishing (`main.py:2006`), *Go* (`main.py:1426`), or closing the camera (`main.py:716`). When the outer loop comes round with `yolov5_count and is_release`, the camera is re-opened (`main.py:1045-1050`).
- Note `self.color` is never set by the YOLO detector, so the bin is again whichever radio button is selected.

## 5. Pick-and-place sequence for myCobot 280 M5

Per-device tables are selected in `device_coord()` (`main.py:443-536`); the 280 M5/Pi entry is `main.py:446-469`:

- `pump_y = -55`, `pump_x = 15` (used only by the QR branch, `main.py:1017-1018`).
- `move_angles = [[0.61, 45.87, -92.37, -41.3, 2.02, 9.58]  # init/home, [18.8, -7.91, -54.49, -23.02, -0.79, -14.76]  # pre-grab]`.
- `move_coords` D/C/A/B (`main.py:457-462`) are retained but **not used for the 280**; instead `new_move_coords_to_angles` (`main.py:463-468`) gives joint-space bin poses: D `[-24.87,-2.98,-92.46,5.88,-3.07,-8.34]`, C `[-13.71,-52.11,-25.4,-4.57,-3.86,-7.73]`, A `[74.0,-18.1,-64.24,-9.84,-0.79,-9.49]`, B `[112.93,3.16,-96.32,0.87,0.26,-9.75]`.
- `home_coords = [145.0, -65.5, 280.1, 178.99, 7.67, -179.9]` (QR branch only).

`moved(x, y)` (`main.py:1812-2046`) runs while `is_pick` is true. For the 280 in shape/keypoints/yolov5 mode (`main.py:1902, 1916-1921`):

1. `send_angles(move_angles[1], 20)` pre-grab pose, no wait (`main.py:1844`).
2. `send_coords([x, y, 170.6, 179.87, -3.78, -62.75], 25, 0)` hover (`main.py:1917`).
3. `send_coords([x, y, camera_z, 179.87, -3.78, -62.75], 25, 0)` descend, then `check_position(..., 1)` (`main.py:1920-1921`). `camera_z` is the Z offset from the offset file (80 for shape, 70 for yolov5). Mode `0` = angular interpolation.
4. `pump_on()` -> `set_basic_output(5, 0)` (`main.py:2054`), then `stop_wait(2)`.
5. Lift: read `get_angles()` until non-empty, then `send_angles([j1, -0.71, -54.49, -23.02, -0.79, j6], 25)` keeping J1/J6 and `check_position(..., 0)` (`main.py:1981-1993`).
6. If not auto mode, pick/recognize buttons are reset (`main.py:1999-2003`).
7. Place (when `place_status`): bin from radio buttons A->2, B->3, C->1, D->0 (`main.py:2008-2015`); 280 uses `send_angles(new_move_coords_to_angles[color], 25)` + `check_position(..., 0)` (`main.py:2020-2022`).
8. `pump_off()` (`main.py:2065-2079`): valve off `set_basic_output(5, 1)`, then vent `set_basic_output(2, 0)` for 1 s, then `set_basic_output(2, 1)`.
9. `send_angles(move_angles[0], 25)` back to home + `check_position` (`main.py:2034-2035`); counters reset; if auto mode, `is_pick` stays true for the next cycle (`main.py:2042-2043`).

`check_position(data, ids, max_same_data_count=50)` (`main.py:1385-1411`) polls `is_in_position(data, ids)` every 0.1 s; because `data` never changes, the `same_data_count` logic is effectively a ~5 s timeout. *Go* (`to_origin_func`, `main.py:1413-1430`) does `pump_off()` then `send_angles(move_angles[0], 30)` and clears the YOLO flags. Pi boards use `RPi.GPIO` pins 20/21 instead of `set_basic_output` (`main.py:2057-2063, 2081-2094`).

## 6. Offsets / calibration persistence

- Files: `libraries/offset/<device>_<algo>.txt`, one per device x algorithm (`color, encode, feature, shape, yolov5`), content is a Python list literal e.g. `['200', '50', '80']`. For the 280 M5: color `[135,20,125]`, encode `[0,-10,70]`, feature `[150,10,70]`, shape `[200,50,80]`, yolov5 `[165,10,70]`. `language.txt` holds `1`/`2` for EN/CN (`main.py:203-205, 2522-2524`).
- Load `offset_change()` (`main.py:2338-2371`): maps combo text -> suffix, reads the file with `eval()`, sets `camera_x, camera_y, camera_z` and fills the three QLineEdits. Called on startup, on device change (`main.py:430`) and on algorithm change (`main.py:2281`).
- Save `insert_offsets()` (`main.py:2373-2416`): validates integers in X -100..300, Y -165..165, Z -60..130, writes `str([x,y,z])` back, updates the live `camera_*` values and shows a QMessageBox.
- Meaning: `camera_x/camera_y` are the arm-frame mm position of the ArUco midpoint (added in `get_position`), `camera_z` is the pick height in mm. ArUco-derived crop/scale (`x1..y2`, `c_x, c_y, ratio`) is recomputed every time the camera opens and is **not** persisted; `close_camera()` resets it via `_init_variable()` (`main.py:731`).

## 7. What main.py does that the sample scripts do NOT

Everything in `aikit_shape.py` / `shape_single_loop.py` / `yolov5_img.py` (ArUco two-marker warm-up, `transform_frame`, `shape_detect`, `post_process`, the 20-sample average, the 5 mm gate, the basic pump on/off and the grab/lift/place/home choreography with `check_position`) already exists there in essentially the same code. main.py adds:

- **Persistent, editable XYZ offsets per device and per algorithm** in `libraries/offset/*.txt` with UI load/validate/save (`main.py:2338-2416`). Samples hard-code `camera_x=162, camera_y=15` and pick Z `65.5` in `move()`.
- **Pick Z taken from the offset file** (`camera_z`) instead of a constant (`main.py:1920`).
- **Joint-space bin placement** for the 280 via `new_move_coords_to_angles` (`main.py:463-468, 2021`) rather than `send_coords(move_coords[color], 40, 1)`.
- **Bin selection by radio button**, not by detected class (`main.py:2008-2015`); `self.color` from the detector is ignored for placement.
- **Different pump-off sequence**: samples toggle pins 2 and 5 together; main.py closes valve 5 then pulses vent pin 2 for 1 s (`main.py:2073-2079`). pump_on uses only pin 5 (`main.py:2054`). Pi/GPIO fallback (`main.py:2057-2063`).
- **Stepwise control**: separate Recognize / Pick / Place / Go toggles plus Auto mode, all gating one shared loop (`main.py:1340-1383, 2315-2336, 1413-1430`), with `is_pick` keeping the arm cycle alive between stages.
- **Device table** for eight robots with per-device speeds, hover heights and angle presets (`main.py:443-536, 1902-1968`), baud auto-select (`main.py:416-438`), serial port enumeration into the combo (`main.py:363-414`), and `pymycobot` version gate (`main.py:26-37`).
- **`check_position` with a timeout** (`main.py:1385-1411`); the samples loop forever.
- **YOLOv5 stored-crop flow**: interactive `selectROI`, save to `res/yolov5_detect.png`, release camera, run calibration + detection on the still, and re-open the camera afterwards (`main.py:1041-1222`). `yolov5_img.py` has a similar `z`-key flow but it is console-driven and ends after one pick. main.py also skips `transform_frame` for YOLO and does per-iteration `decide_move` with no averaging.
- **Shape/YOLO crop ratio retune** (`0.84/1.08` vs samples' `0.88/1.06`, `main.py:1524-1525`).
- **Model/class loading at algorithm switch** instead of at construction, with the OpenCV-4 check surfaced in the UI (`main.py:2284-2297`).
- **Qt rendering of frames and detections** (`QImage`/`QPixmap` with aspect-preserving scaling, `main.py:1093-1105`), prompt label messages in EN/CN, image-coordinate and live-arm-coordinate displays (`main.py:1501-1505, 2466-2489`).
- **Frameless window chrome**, drag/resize handling, bilingual UI retranslation and `language.txt` persistence (`main.py:213-354, 2511-2639`).
- **Logging to file** with `libraries/log/logfile.py` (root logger, INFO, timestamp bug means a single ever-growing file).
- **PyInstaller resource path handling** (`main.py:2757-2763`, `main.spec`).
- Extra algorithms the samples cover separately but main.py integrates in the same loop: color (HSV, `main.py:1532-1611`), keypoints/SIFT with `res/A..D` training crops and the Add/Cut capture flow (`main.py:1615-1685, 2097-2266`), and QR/ArUco pose with camera intrinsics (`main.py:995-1040`).

Things main.py gets wrong that the rebuild should not copy: motion on the GUI thread (`main.py:1780`), four duplicated calibration state machines, `eval()` on offset files, NMS inside the detection loop (`main.py:2698`), the useless `device == 'yolov5'` check (`main.py:1778`), and the log filename bug.

## 8. Suggested clean rebuild structure

- `calibration.py`: `ArucoCalibrator` (collect N marker frames -> crop rect + `c_x, c_y, ratio`), `PixelToArm(camera_x, camera_y)` with `to_arm(px, py)`; crop ratios as constructor parameters.
- `detectors/shape.py`, `detectors/yolov5.py`: pure functions `detect(frame) -> list[Detection(cx, cy, label, conf, bbox)]`; YOLO does NMS once after the loop and exposes a class allow-list.
- `offsets.py`: JSON (not `eval`) store keyed by `(device, algorithm)` -> `{x, y, z}` with range validation; import the existing `.txt` values once.
- `robot/mycobot280m5.py`: `PickPlaceController` holding the angle tables, `pick(x, y, z)`, `place(bin)`, `home()`, pump on/off, `wait_in_position(timeout)`. Runs in a `QThread`/worker with `pyqtSignal`s for progress and errors; never call pymycobot from the GUI thread.
- `camera.py`: `QThread` frame grabber emitting `np.ndarray` frames; a separate "still image" source for the YOLO stored-crop mode so the same pipeline runs on live or captured input.
- `ui/`: thin PyQt window that only toggles state and renders frames; a `Pipeline` object composes camera -> calibrator -> detector -> averaging/stability gate -> controller.
- Keep bin choice explicit: either map detector class -> bin (sample behaviour) or radio button (main.py behaviour), configurable.

## 9. What REA reported

Three attempts were made (`rea analyze`, `rea inspect-desktop-application`, `rea inspect-artifact`, each with a 3-minute timeout and node-portable on PATH):

- `rea analyze C:\Users\AiUser1\Desktop\AI_KIT_UI --json` ran its JavaScript/Electron application analyzer: `relevant_files: 0`, `parsed_javascript_files: 0`, empty graphs, no routes, no IPC. It did not recognise Python.
- `rea inspect-desktop-application ... --json` returned only a file inventory (paths, sizes, inode/mtime metadata) with `read_status: not-selected` for every file and no facts.
- `rea inspect-artifact main.py --json` failed: `"Cannot open artifact: unsupported binary format"` (`code: target_unavailable`).

Conclusion: REA is not useful for plain Python source; everything above comes from reading main.py directly.
