# MAA Task Bar Hero
# Concept and direction by Marcus Xu.
# Built with Codex as a coding assistant.
# Shared for learning, experimentation, and automation research.

from collections import Counter
import functools
import time
import winsound
import cv2
import numpy as np
from debug_files import LOGS_FOLDER_NAME
from stats_log import StatsLog, archive_detail_log, build_time
from vision import (
    find_window_by_title_keyword,
    capture_window,
    save_debug_screenshot,
    configure_visual_detection,
    configure_navigation_visual_observation,
    get_last_window_lookup_error,
    check_template_loadable,
    load_template,
    match_template,
    save_visual_debug_artifacts,
    clamp_region,
    crop,
    get_expanded_roi_retry_reason,
    detect_all_chests,
    draw_regions,
    draw_detections,
    save_all_regions,
    detect_blue_log,
    find_template_in_box,
    detect_current_stash_page,
    check_stash_grid_space,
    detect_clear_screen,
    collect_detection_snapshot,
    detect_level_in_map,
    find_level_dot_left_of_text,
    verify_current_level_selected_by_green_text,
    level_match_passes_expected_y,
    find_best_difficulty_anchor,
    build_chapter_geometry,
    point_inside_region,
    collect_chapter_tab_candidates,
    find_current_chapter,
    find_act_ribbon,
    find_chapter_tab_candidate,
    empty_route_target_observation,
    observe_route_target_state_from_image,
    route_target_identity_matches,
    route_target_invariant_passes,
    route_target_invariant_confidence_is_strong,
)
from route_config import (
    ROUTE,
    AVAILABLE_LEVELS,
    ENABLE_ROUTE_NAVIGATION,
    MAP_SCROLL_CHUNK_REPEAT,
    MAP_SCROLL_CHUNKS_PER_DIRECTION,
    NAV_CLICK_DELAY_SECONDS,
    LEVEL_MATCH_THRESHOLD,
    LEVEL_DOT_WHITE_TEMPLATE,
    LEVEL_DOT_GREEN_TEMPLATE,
    LEVEL_DOT_WHITE_MATCH_THRESHOLD,
    LEVEL_DOT_GREEN_MATCH_THRESHOLD,
    DIFFICULTY_TEMPLATES,
    CHAPTER_TEMPLATES,
    DIFFICULTY_MATCH_THRESHOLD,
    CHAPTER_MATCH_THRESHOLD,
    CHEST_TIER_BREAKPOINTS,
    get_chest_tier_for_route,
)
import win32gui
import json
import os
import sys
import threading
import traceback
import ctypes
import win32con
import win32api
from actions import InputController
from instance_lock import BOT_LOCK_NAME, acquire_instance_lock
from logger import safe_print, sanitize_text_for_output, timestamp
from state import (
    BotRuntimeState,
    FREEZE_SECONDS_AFTER_SWITCH,
    POST_BOSS_DROP_WINDOW_SECONDS,
    RECOVERY_REWARD_HANDLED,
    STATE_FREEZE_AFTER_SWITCH,
    STATE_PLAGUELANDS,
    STATE_LOOK_FOR_BLUE_DROP,
    STATE_LOOK_FOR_BOSS,
    STATE_NAVIGATION_FAILED,
    STATE_STARTUP_NAVIGATION,
    blue_signal_recent,
    chapter_number_from_key,
    get_no_chest_policy,
    route_identity,
    route_target_label,
    same_tier_priority_sort_key,
    same_tier_route_copy,
)
from config import (
    APP_VERSION,
    CONFIG_FILE_NAME,
    EMERGENCY_HOTKEY_MODIFIERS,
    EMERGENCY_STOP_EXIT_CODE,
    ITEM_GRADES,
    emit_config_load_messages,
    get_base_dir,
    get_config,
    get_emergency_hotkey,
    get_dungeon_difficulty,
    get_dungeon_level,
    get_plaguelands_difficulty,
    get_plaguelands_intensity,
    get_effective_thresholds,
    get_recognition_mode,
    get_threshold,
)


def env_flag(name, default=False):
    value = os.environ.get(name)

    if value is None:
        return default

    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_positive_int(name, default):
    value = os.environ.get(name)

    if value is None:
        return default

    try:
        value = int(value)
    except ValueError:
        return default

    return value if value > 0 else default


def config_bool(name, default):
    value = get_config().get(name, default)

    if isinstance(value, bool):
        return value

    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}

    return bool(value)


def config_positive_int(name, default):
    value = get_config().get(name, default)

    try:
        value = int(value)
    except (TypeError, ValueError):
        return default

    return value if value > 0 else default


def config_non_negative_int(name, default):
    value = get_config().get(name, default)

    try:
        value = int(value)
    except (TypeError, ValueError):
        return default

    return value if value >= 0 else default


def config_int(name, default):
    value = get_config().get(name, default)

    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def config_optional_non_negative_int(name, default=None):
    value = get_config().get(name, default)

    if value is None:
        return default

    try:
        value = int(value)
    except (TypeError, ValueError):
        return default

    return value if value >= 0 else default


def config_non_negative_float(name, default):
    value = get_config().get(name, default)

    try:
        value = float(value)
    except (TypeError, ValueError):
        return default

    return value if value >= 0 else default


def config_hsv_triplet(name, default):
    value = get_config().get(name, default)

    if not isinstance(value, (list, tuple)) or len(value) != 3:
        return tuple(default)

    try:
        return tuple(max(0, min(255, int(component))) for component in value)
    except (TypeError, ValueError):
        return tuple(default)


def config_choice(name, default, allowed):
    value = str(get_config().get(name, default)).strip().lower()
    return value if value in allowed else default


def maybe_save_debug_screenshot(img, folder, prefix):
    if not SAVE_DEBUG_SCREENSHOTS:
        return None

    return save_debug_screenshot(img, folder=folder, prefix=prefix)


def get_debug_dir():
    return get_base_dir() / "debug"


##Parameters For Test Purpose##
WINDOW_KEYWORD = "TaskBarHero"
ENABLE_CLICKING = False
AUTO_OPEN_CONFIRMED_BLUE_CHEST = env_flag("MAATBH_AUTO_OPEN_BLUE", True)
SHOW_PREVIEW = env_flag("MAATBH_SHOW_PREVIEW", False)
NAVIGATE_ON_START = env_flag("MAATBH_NAVIGATE_ON_START", True)
STARTUP_NAV_RETRY_SECONDS = 5.0
MANUAL_NAV_COOLDOWN_SECONDS = 2.0
RECOGNITION_MODE = get_recognition_mode()
EFFECTIVE_RECOGNITION_THRESHOLDS = get_effective_thresholds()
CHAPTER_TAB_CANDIDATE_THRESHOLD = get_threshold("chapter_tab_candidate", 0.80)
CHAPTER_TAB_CLUSTER_X_TOLERANCE = 32
CHAPTER_TAB_CLUSTER_Y_TOLERANCE = 22
CLEAR_TEMPLATE_PATH = "templates/general/task_clear.png"
LEVEL_DOT_MAX_VERTICAL_DISTANCE = 25
CHAPTER_CANDIDATE_AMBIGUITY_MARGIN = 0.03
CHAPTER_AMBIGUOUS_CLICK_VERIFY_ENABLED = config_bool(
    "chapter_ambiguous_click_verify_enabled",
    True
)
CHAPTER_AMBIGUOUS_CLICK_MAX_ATTEMPTS = config_positive_int(
    "chapter_ambiguous_click_max_attempts",
    1
)
CHAPTER_AMBIGUOUS_MIN_CONFIDENCE = config_non_negative_float(
    "chapter_ambiguous_min_confidence",
    CHAPTER_TAB_CANDIDATE_THRESHOLD
)
CHAPTER_GEOMETRY_FALLBACK_ENABLED = config_bool("chapter_geometry_fallback_enabled", True)
CHAPTER_GEOMETRY_TOLERANCE_PX = config_non_negative_int("chapter_geometry_tolerance_px", 18)
# The act ribbon under the act tabs names the current act ("Act 3").
ACT_RIBBON_MATCH_THRESHOLD = config_non_negative_float("act_ribbon_match_threshold", 0.93)
# Act tab centers relative to the difficulty dropdown center; the tab row sits right under it.
ACT_TAB_OFFSETS_FROM_DIFFICULTY_DROPDOWN = {
    "chapter_1": (-118, 37),
    "chapter_2": (-54, 37),
    "chapter_3": (10, 37),
}
# After a PORTAL click the view is re-read this often until it shows the target.
PORTAL_VIEW_POLL_SECONDS = 0.25
DIFFICULTY_SWITCH_TIMEOUT_SECONDS = 3.0
ACT_SWITCH_TIMEOUT_SECONDS = 2.0
CHAPTER_GEOMETRY_MIN_CONFIDENCE = config_non_negative_float(
    "chapter_geometry_min_confidence",
    0.78,
)
CHAPTER_GEOMETRY_REQUIRE_DYNAMIC_ANCHOR = config_bool(
    "chapter_geometry_require_dynamic_anchor",
    True,
)
MOUSE_PARKING_ENABLED = config_bool("mouse_parking_enabled", True)
MOUSE_PARKING_X = config_optional_non_negative_int("mouse_parking_x", None)
MOUSE_PARKING_Y = config_optional_non_negative_int("mouse_parking_y", None)
MOUSE_PARKING_WAIT_SECONDS = config_non_negative_float("mouse_parking_wait_seconds", 0.15)
MOUSE_PARKING_BEFORE_CHAPTER_DETECTION = config_bool(
    "mouse_parking_before_chapter_detection",
    True
)
MOUSE_PARKING_BEFORE_DIFFICULTY_DETECTION = config_bool(
    "mouse_parking_before_difficulty_detection",
    True
)
MOUSE_PARKING_BEFORE_LEVEL_DETECTION = config_bool(
    "mouse_parking_before_level_detection",
    False
)
MOUSE_PARKING_MODE = config_choice(
    "mouse_parking_mode",
    "normal",
    {"disabled", "recovery_only", "normal"},
)
MOUSE_PARKING_STATIC_X = config_non_negative_int("mouse_parking_static_x", 320)
MOUSE_PARKING_STATIC_Y = config_non_negative_int("mouse_parking_static_y", 120)
MOUSE_PARKING_FAIL_SAFE_RELOCATE_ENABLED = config_bool(
    "mouse_parking_fail_safe_relocate_enabled",
    True,
)
MOUSE_PARKING_FAIL_SAFE_MIN_SCREEN_MARGIN_PX = config_non_negative_int(
    "mouse_parking_fail_safe_min_screen_margin_px",
    60,
)
MOUSE_PARKING_FALLBACK_STATIC_X = config_non_negative_int("mouse_parking_fallback_static_x", 320)
MOUSE_PARKING_FALLBACK_STATIC_Y = config_non_negative_int("mouse_parking_fallback_static_y", 220)
# Between actions the cursor rests on the HERO title (middle panel), which opens no tooltip.
MOUSE_REST_TEMPLATE_PATH = get_config().get("mouse_rest_template", "templates/general/hero_title.png")
MOUSE_REST_MATCH_THRESHOLD = 0.80
MOUSE_FAIL_SAFE_MARGIN_PX = config_non_negative_int("mouse_fail_safe_margin_px", 40)
MOUSE_MOVEMENT_FAIL_SAFE_POLICY = config_choice(
    "mouse_movement_fail_safe_policy",
    "return_failure",
    {"return_failure"},
)
COORDINATE_SCALING_ENABLED = config_bool("coordinate_scaling_enabled", True)
COORDINATE_SCALING_AUTO_DETECT = config_bool("coordinate_scaling_auto_detect", True)
COORDINATE_SCALING_TOLERANCE = config_non_negative_float("coordinate_scaling_tolerance", 0.05)
PAUSE_ON_SEVERE_COORDINATE_MISMATCH = config_bool("pause_on_severe_coordinate_mismatch", False)
# The open difficulty list always shows these rows in this order under the dropdown;
# the current difficulty is only highlighted.
DIFFICULTY_DROPDOWN_ORDER = ("normal", "nightmare", "hell", "torment")
DIFFICULTY_DROPDOWN_ROW_SPACING_PX = config_non_negative_int(
    "difficulty_dropdown_row_spacing_px",
    20,
)
DIFFICULTY_DROPDOWN_FIRST_ROW_OFFSET_Y = config_non_negative_int(
    "difficulty_dropdown_first_row_offset_y",
    23,
)
DIFFICULTY_DROPDOWN_OPTION_X_OFFSET = config_int(
    "difficulty_dropdown_option_x_offset",
    0,
)
DIFFICULTY_LIST_OPEN_TIMEOUT_SECONDS = 1.5
SAME_TIER_SUBSTITUTION_ENABLED = config_bool("same_tier_substitution_enabled", True)
SAME_TIER_SUBSTITUTION_MAX_CANDIDATES = config_positive_int(
    "same_tier_substitution_max_candidates",
    3,
)
SAME_TIER_SUBSTITUTION_PREFER_FARM_PLAN_ROUTES = config_bool(
    "same_tier_substitution_prefer_farm_plan_routes",
    True,
)
SAME_TIER_SUBSTITUTION_ALLOW_CROSS_DIFFICULTY = config_bool(
    "same_tier_substitution_allow_cross_difficulty",
    True,
)
DYNAMIC_SCROLL_FOCUS_ENABLED = config_bool("dynamic_scroll_focus_enabled", True)
DYNAMIC_SCROLL_FOCUS_MIN_ANCHOR_CONFIDENCE = config_non_negative_float(
    "dynamic_scroll_focus_min_anchor_confidence",
    0.78,
)
DYNAMIC_SCROLL_FOCUS_Y = config_non_negative_int("dynamic_scroll_focus_y", 520)
DYNAMIC_SCROLL_FOCUS_EDGE_MARGIN_PX = config_non_negative_int(
    "dynamic_scroll_focus_edge_margin_px",
    40,
)
NAVIGATION_FAILURE_POLICY = config_choice(
    "navigation_failure_policy",
    "skip_route",
    {"skip_route", "pause"},
)
MAX_CONSECUTIVE_NAVIGATION_SKIPS = config_positive_int(
    "max_consecutive_navigation_skips",
    3,
)
SHOW_NAVIGATION_FAILURE_WARNING = config_bool("show_navigation_failure_warning", True)


# Adjust these if your current boxes are different.
# Format: (x1, y1, x2, y2)
REGIONS = {
    # Fixed panels
    "hero_panel": (0, 220, 640, 680),
    "map_panel": (340, 250, 970, 680),

    # Moving battle/search bands
    "battle_top": (0, 0, 975, 172),
    "battle_bottom": (0, 725, 970, 850),

    # Moving log bands
    "log_top": (0, 180, 970, 200),
    "log_bottom": (0, 690, 970, 715),
}

BATTLE_SEARCH_REGION_NAMES = [
    "battle_top",
    "battle_bottom",
]

REGION_COLORS = {
    "hero_panel": (0, 255, 0),          # green
    "map_panel": (0, 255, 0),           # green

    "battle_top": (255, 255, 0),        # cyan-ish in BGR
    "battle_bottom": (255, 255, 0),     # cyan-ish in BGR

    "log_top": (0, 165, 255),           # orange
    "log_bottom": (0, 165, 255),        # orange
}

REGIONS.update({
    # Route navigation searches inside the existing map panel. These aliases
    # are for matcher code only and are hidden from the preview overlay.
    "top_ui_area": REGIONS["map_panel"],
    "map_ui_area": REGIONS["map_panel"],

    # Backward-compatible aliases
    "difficulty_area": REGIONS["map_panel"],
    "difficulty_dropdown_area": REGIONS["map_panel"],
    "chapter_tabs_area": REGIONS["map_panel"],
})

PREVIEW_REGION_NAMES = {
    "hero_panel",
    "map_panel",
    "battle_top",
    "battle_bottom",
    "log_top",
    "log_bottom",
}

DETECTION_COLORS = {
    "blue": (255, 120, 0),      # blue-ish in BGR
    "brown": (0, 180, 255),     # orange/brown-ish in BGR
    "act_boss": (0, 0, 255),    # red in BGR
}


##GLOBAL VARIABLES##
bot_state = STATE_LOOK_FOR_BOSS
freeze_start_time = time.time()
state_memory = BotRuntimeState()

MATCH_THRESHOLD = get_threshold("chest_match", 0.80)
BOSS_WARNING_CONFIDENCE_THRESHOLD = get_threshold("boss_warning", 0.85)
CLEAR_MATCH_THRESHOLD = get_threshold("clear_match", 0.85)
DIFFICULTY_MATCH_THRESHOLD = get_threshold("difficulty", DIFFICULTY_MATCH_THRESHOLD)
CHAPTER_MATCH_THRESHOLD = get_threshold("chapter_match", CHAPTER_MATCH_THRESHOLD)
LEVEL_DOT_WHITE_MATCH_THRESHOLD = get_threshold("level_dot_white", LEVEL_DOT_WHITE_MATCH_THRESHOLD)
LEVEL_DOT_GREEN_MATCH_THRESHOLD = get_threshold("level_dot_green", LEVEL_DOT_GREEN_MATCH_THRESHOLD)
LEVEL_STRONG_ACCEPT_THRESHOLD = max(0.88, get_threshold("current_level_detection", LEVEL_MATCH_THRESHOLD))
LEVEL_CAUTIOUS_ACCEPT_THRESHOLD = get_threshold("level_cautious_accept", None)
DEFAULT_MAX_TRIALS_IF_NO_CHEST = config_positive_int("default_max_trials_if_no_chest", 2)
DEFAULT_NO_CHEST_RETRIES = get_config().get(
    "default_no_chest_retries",
    max(0, DEFAULT_MAX_TRIALS_IF_NO_CHEST - 1)
)
POST_CLEAR_REWARD_WAIT_SECONDS = config_non_negative_float("post_clear_reward_wait_seconds", 3.0)
SAVE_DEBUG_SCREENSHOTS = config_bool("save_debug_screenshots", False)
MAX_ROUTE_NAVIGATION_RETRIES = config_non_negative_int("max_route_navigation_retries", 2)
NAVIGATION_RECOVERY_MAX_ATTEMPTS = config_positive_int("navigation_recovery_max_attempts", 2)
USE_FAST_BOUNDARY_SCROLL = config_bool("use_fast_boundary_scroll", True)
FAST_SCROLL_REPEAT = config_positive_int(
    "fast_scroll_repeat",
    MAP_SCROLL_CHUNK_REPEAT * MAP_SCROLL_CHUNKS_PER_DIRECTION
)
FAST_SCROLL_USE_BURST = config_bool("fast_scroll_use_burst", True)
FAST_SCROLL_BURST_COUNT = config_positive_int("fast_scroll_burst_count", 4)
FAST_SCROLL_PAUSE = config_non_negative_float("fast_scroll_pause", 0.25)
USE_EXPANDED_ROI_RETRY = config_bool("use_expanded_roi_retry", True)
EXPANDED_ROI_MARGIN_PX = config_non_negative_int("expanded_roi_margin_px", 48)
EXPANDED_ROI_SCALE_FACTOR = max(
    1.0,
    config_non_negative_float("expanded_roi_scale_factor", 1.15)
)
EXPANDED_ROI_ONLY_ON_UI_WARNING = config_bool("expanded_roi_only_on_ui_warning", True)
LEVEL_Y_POSITION_TOLERANCE_PX = config_non_negative_int("level_y_position_tolerance_px", 5)
ROUTE_INVARIANT_ALLOW_SELECTED_EVIDENCE = config_bool(
    "route_invariant_allow_selected_evidence",
    True,
)
ROUTE_INVARIANT_LEVEL_CONFIDENCE_FLOOR = config_non_negative_float(
    "route_invariant_level_confidence_floor",
    0.88,
)
ROUTE_INVARIANT_GREEN_DOT_MIN_CONFIDENCE = config_non_negative_float(
    "route_invariant_green_dot_min_confidence",
    0.75,
)
ROUTE_INVARIANT_REQUIRE_LEVEL_Y_OK = config_bool(
    "route_invariant_require_level_y_ok",
    True,
)
LEVEL_NEAR_MATCH_MARGIN = config_non_negative_float("level_near_match_margin", 0.10)
SELECTED_LEVEL_GREEN_PIXEL_MIN = config_non_negative_int("selected_level_green_pixel_min", 20)
SELECTED_LEVEL_GREEN_RATIO_MIN = config_non_negative_float("selected_level_green_ratio_min", 0.03)
SELECTED_LEVEL_GREEN_HSV_LOWER = config_hsv_triplet("selected_level_green_hsv_lower", [35, 40, 40])
SELECTED_LEVEL_GREEN_HSV_UPPER = config_hsv_triplet("selected_level_green_hsv_upper", [95, 255, 255])
ASSUME_MAILBOX_AFTER_MAX_TRIALS = config_bool("assume_mailbox_after_max_trials", True)
STOP_IF_BLUE_CHEST_FOUND = config_bool("stop_if_blue_chest_found", True)
BLUE_CHEST_OPEN_TIMEOUT_SECONDS = 2.0
# Counted from starting the move to a stage. Only the shortest stages clear faster, so a blue
# chest seen sooner almost always queued earlier, while the bot was off or on another stage.
STAGE_FIRST_CHEST_MIN_SECONDS = 30.0
OPEN_ALL_BOXES_ON_SAME_LEVEL = config_bool("open_all_boxes_on_same_level", True)
# With the Rune of Opening, Space opens every queued chest of every type at once.
HAS_RUNE_OF_OPENING = env_flag(
    "MAATBH_HAS_RUNE_OF_OPENING",
    config_bool("has_rune_of_opening", False),
)
NON_BLUE_BOX_CLICK_COOLDOWN_SECONDS = config_non_negative_float(
    "non_blue_box_click_cooldown_seconds",
    1.0,
)
RECOVER_ORPHAN_BLUE_CHEST_BEFORE_BOSS = config_bool(
    "recover_orphan_blue_chest_before_boss",
    True,
)
ORPHAN_BLUE_CHEST_CONFIRM_CYCLES = config_positive_int(
    "orphan_blue_chest_confirm_cycles",
    2,
)
ORPHAN_BLUE_CHEST_NEAR_THRESHOLD_MARGIN = config_non_negative_float(
    "orphan_blue_chest_near_threshold_margin",
    0.03,
)
MOVE_BACKPACK_TO_STORAGE_AFTER_NON_BLUE_BOX = env_flag(
    "MAATBH_MOVE_TO_STORAGE_AFTER_NON_BLUE_BOX",
    config_bool("move_backpack_to_storage_after_non_blue_box", True),
)
AUTO_SWITCH_STASH_WHEN_FULL = config_bool("auto_switch_stash_when_full", True)
MAX_STASH_PAGES_TO_SCAN = config_positive_int("max_stash_pages_to_scan", 4)
STASH_TAB_MATCH_THRESHOLD = config_non_negative_float("stash_tab_match_threshold", 0.80)
# The open tab's selected look scores 1.00 on it and at most about 0.55 on the other tabs.
STASH_TAB_SELECTED_THRESHOLD = 0.9
STORAGE_ANCHOR_MATCH_THRESHOLD = config_non_negative_float("storage_anchor_match_threshold", 0.80)
STASH_LAST_SLOT_BLANK_THRESHOLD = config_non_negative_float("stash_last_slot_blank_threshold", 0.85)
STASH_LAST_SLOT_UNCERTAIN_MARGIN = config_non_negative_float("stash_last_slot_uncertain_margin", 0.05)
STASH_SWITCH_WAIT_SECONDS = config_non_negative_float("stash_switch_wait_seconds", 0.6)
STORAGE_ANCHOR_TEMPLATE = get_config().get("storage_anchor_template", "templates/general/anchor_storage.png")
STASH_SORT_TEMPLATE = get_config().get("stash_sort_template", "templates/general/stash_sort.png")
SORT_STASH_BEFORE_FULL_CHECK = config_bool("sort_stash_before_full_check", True)
POST_STASH_SORT_WAIT_SECONDS = config_non_negative_float("post_stash_sort_wait_seconds", 0.4)
STASH_BLANK_TEMPLATE = get_config().get("stash_blank_template", "templates/general/blank.png")
STASH_TAB_TEMPLATES = get_config().get("stash_tab_templates", {
    "stash_1": "templates/general/stash_1.png",
    "stash_2": "templates/general/stash_2.png",
    "stash_3": "templates/general/stash_3.png",
    "stash_4": "templates/general/stash_4.png",
})
# How each tab looks while it is the open page (brighter and taller than the others).
STASH_TAB_SELECTED_TEMPLATES = get_config().get("stash_tab_selected_templates", {
    "stash_1": "templates/general/stash_1_selected.png",
    "stash_2": "templates/general/stash_2_selected.png",
    "stash_3": "templates/general/stash_3_selected.png",
    "stash_4": "templates/general/stash_4_selected.png",
})
STACK_STASH_AFTER_TRANSFER = env_flag(
    "MAATBH_STACK_STASH_AFTER_TRANSFER",
    config_bool("stack_stash_after_transfer", True),
)
STASH_STACK_PAGES = get_config().get("stash_stack_pages", ["stash_1", "stash_2", "stash_3", "stash_4"])
BACKPACK_TO_STORAGE_TEMPLATE_PATH = "templates/general/backpack_to_storage_button.png"
ACT_BOSS_CHEST_TEMPLATE = "templates/general/chest_act_boss.png"
# Soulstones summon act bosses: after a blue chest the bot fights the hardest
# unlocked "-10" stage for every difficulty it holds soulstones for.
USE_SOULSTONES_FOR_ACT_BOSSES = env_flag(
    "MAATBH_USE_SOULSTONES",
    config_bool("use_soulstones_for_act_bosses", False),
)
# Each difficulty's soulstone has its own icon; the hover tooltip title confirms
# the difficulty.
SOULSTONE_ICON_TEMPLATES = get_config().get("soulstone_icon_templates", [
    "templates/general/soulstone_icon_torment.png",
    "templates/general/soulstone_icon_hell.png",
    "templates/general/soulstone_icon_nightmare.png",
    "templates/general/soulstone_icon_normal.png",
])
SOULSTONE_TITLE_TEMPLATES = get_config().get("soulstone_title_templates", {
    "torment": "templates/general/soulstone_title_torment.png",
    "hell": "templates/general/soulstone_title_hell.png",
    "nightmare": "templates/general/soulstone_title_nightmare.png",
    "normal": "templates/general/soulstone_title_normal.png",
})
# The backpack grid (7 x 3) sits under the HERO portrait; its first slot center is
# this far from the HERO title's center.
HERO_TITLE_TEMPLATE_PATH = "templates/general/hero_title.png"
BACKPACK_GRID_OFFSET_FROM_HERO_TITLE = (-118, 208)
BACKPACK_GRID_ROWS = 3
BACKPACK_GRID_COLS = 7
# The backpack shows 3 of its 15 rows (104 slots and a "+" expand slot) and scrolls 30 px
# per wheel notch, so this many notches up always reaches its top from anywhere.
BACKPACK_SCROLL_TO_TOP_NOTCHES = 25

# Auto synthesis in the Cube, run when the inventory (backpack) is full.
AUTO_SYNTHESIS_ENABLED = env_flag("MAATBH_AUTO_SYNTHESIS", config_bool("auto_synthesis_enabled", False))
# Each is synthesized with the game's Auto Fill, so its level range, its Lv toggle and the grades
# ticked in its Auto Fill settings (Ver 1.4.0) decide what gets combined; the bot sets none of them.
AUTO_SYNTHESIS_CATEGORIES = ("equipment", "materials", "accessories")
# Each category is synthesized until Auto Fill can't make a full set; this is only a safety stop.
AUTO_SYNTHESIS_MAX_ROUNDS = 100
# After a Cube run that synthesized nothing, wait this long before opening the Cube again,
# so a full inventory with nothing to combine doesn't cost a Cube run after every stash pass.
AUTO_SYNTHESIS_RETRY_MINUTES = config_non_negative_float("auto_synthesis_retry_minutes", 10)
last_empty_synthesis_at = None
CUBE_TITLE_TEMPLATE_PATH = "templates/general/cube_title.png"
CUBE_MODE_SYNTHESIS_TEMPLATE_PATH = "templates/general/cube_mode_synthesis.png"
CUBE_FILL_ICON_TEMPLATE_PATHS = {
    "equipment": "templates/general/cube_fill_equipment.png",
    "materials": "templates/general/cube_fill_materials.png",
    "accessories": "templates/general/cube_fill_accessories.png",
}
# Since Ver 1.4.0 including stash items is a toggle that shows a chest beside the bag while on.
CUBE_INCLUDE_STASH_ON_TEMPLATE_PATH = "templates/general/cube_include_stash_on.png"
CUBE_MODE_ALCHEMY_TEMPLATE_PATH = "templates/general/cube_mode_alchemy.png"
# Goblin Coins (from Gold Smelter chests) are only good for Alchemy, so the bot turns them into gold
# before they reach the stash. Alchemy converts ANY item, so only this exact picture counts: the
# Immortal "Pure Goblin Coin" from Torment level 3. Other coin grades, and gold ingots (which have
# other uses), don't match and are left alone.
GOBLIN_COIN_TEMPLATE_PATH = "templates/general/goblin_coin_pure.png"
GOBLIN_COIN_MATCH_THRESHOLD = 0.9
GOBLIN_COIN_MAX_ROUNDS = 12
CUBE_GRID_CELLS = 9
# Convert asks first: "Items will be removed by alchemy that cannot be recovered. Proceed?"
ALCHEMY_WARNING_TEXT_TEMPLATE_PATH = "templates/general/alchemy_warning_text.png"
ALCHEMY_CONFIRM_TEMPLATE_PATH = "templates/general/alchemy_confirm.png"
ALCHEMY_MATCH_THRESHOLD = 0.9
# The backpack scrolls 30 px per notch and a row is 40 px: 4 notches show the next 3 rows.
BACKPACK_PAGE_NOTCHES = 4
BACKPACK_PAGES = 5
goblin_coins_expected = False
ITEM_LOCK_BADGE_TEMPLATE_PATH = "templates/general/item_lock_badge.png"
ITEM_LOCK_BADGE_MASK_PATH = "templates/general/item_lock_badge_mask.png"
CUBE_MATCH_THRESHOLD = 0.9
ITEM_LOCK_MATCH_THRESHOLD = 0.8
# Tidying after a synthesis uses the stash's Take All button and the backpack's sort
# button (next to the Inventory tab).
STASH_TAKE_ALL_TEMPLATE_PATH = "templates/general/stash_take_all.png"
BACKPACK_SORT_TEMPLATE_PATH = "templates/general/backpack_sort.png"
BUTTON_MATCH_THRESHOLD = 0.9
# Cube controls relative to the CUBE title center (the panel replaces PORTAL on the right).
CUBE_OFFSETS = {
    "mode_dropdown": (-58, 43),
    "mode_synthesis": (-53, 69),
    "mode_alchemy": (-53, 95),
    "auto_fill": (-63, 266),
    "auto_fill_menu": (3, 266),
    "auto_fill_icon": (-101, 267),
    "synthesize": (72, 266),
    # In Alchemy the same button converts the grid into gold.
    "alchemy_convert": (72, 266),
    "return_items": (-75, 214),
    "equipment": (-51, 298),
    "materials": (-51, 325),
    "accessories": (-51, 351),
    "include_stash_toggle": (-93, 302),
}
CUBE_GRID_COLUMNS = (-42, -2, 39)
CUBE_GRID_ROWS = (127, 168, 208)
# A synthesis result appears in the middle cell of the 3x3 grid.
CUBE_RESULT_CELL = 4
# Round buttons in the HERO panel that switch the right-hand panel, relative to the HERO title.
# Ver 1.4.0 added a Village button between the Cube and the PORTAL, which moved them all.
HERO_PANEL_BUTTON_OFFSETS = {"stash": (-122, 376), "cube": (25, 376), "portal": (123, 376)}
# The button at the right end of the battle bar hides every panel; its arrow points up while they are hidden.
PANELS_HIDDEN_BUTTON_TEMPLATE_PATH = "templates/general/panels_hidden_button.png"
PANELS_HIDDEN_BUTTON_MATCH_THRESHOLD = 0.9
SOULSTONE_MATCH_THRESHOLD = config_non_negative_float("soulstone_match_threshold", 0.85)
SOULSTONE_TOOLTIP_WAIT_SECONDS = config_non_negative_float("soulstone_tooltip_wait_seconds", 1.5)
SOULSTONE_SCAN_MAX_AGE_SECONDS = 60
ACT_BOSS_FIGHT_TIMEOUT_SECONDS = config_non_negative_float("act_boss_fight_timeout_seconds", 300.0)
ACT_BOSS_CHEST_WAIT_SECONDS = config_non_negative_float("act_boss_chest_wait_seconds", 10.0)
# After a win the game shows CLEAR, then goes back to the stage it left; the next fight
# waits at most this long for that.
ACT_BOSS_RETURN_TIMEOUT_SECONDS = config_non_negative_float("act_boss_return_timeout_seconds", 20.0)
ACT_BOSS_MAX_ATTEMPTS = env_positive_int(
    "MAATBH_ACT_BOSS_MAX_ATTEMPTS",
    config_positive_int("act_boss_max_attempts", 1),
)
# "Use all soulstones" keeps fighting until none are left; every fight uses one,
# so the safety limit only trips if soulstones somehow stop being used up.
ACT_BOSS_USE_ALL_SOULSTONES = env_flag(
    "MAATBH_ACT_BOSS_USE_ALL",
    config_bool("act_boss_use_all_soulstones", False),
)
ACT_BOSS_USE_ALL_SAFETY_LIMIT = 50
ACT_BOSS_DIFFICULTY_ORDER = ("torment", "hell", "nightmare", "normal")
ACT_BOSS_ACT_ORDER = (3, 2, 1)
# The current stage (the one with the flag) is the only stage drawn with a bright
# green highlight: its dot ring and its label.
CURRENT_STAGE_GREEN_HSV_LOWER = (45, 150, 150)
CURRENT_STAGE_GREEN_HSV_UPPER = (75, 255, 255)
CURRENT_STAGE_GREEN_MIN_PIXELS = 150
CURRENT_STAGE_LABEL_MATCH_THRESHOLD = 0.75
# PORTAL map area (below the act tabs) relative to the difficulty dropdown center.
PORTAL_MAP_OFFSETS_FROM_DIFFICULTY_DROPDOWN = (-146, 56, 154, 366)
# Plaguelands: when Contamination is over half, enter at the difficulty and Plague Intensity
# chosen in the GUI, stay until the game forces the hero out at 0, then go back to the first
# stage of the plan.
PLAGUELANDS_ENABLED = env_flag("MAATBH_PLAGUELANDS", config_bool("plaguelands_enabled", False))
# "hardest" is the first of PLAGUELANDS_DIFFICULTY_ORDER that shows the tab; "highest" is the
# highest Plague Intensity unlocked.
PLAGUELANDS_DIFFICULTY = get_plaguelands_difficulty(os.environ.get("MAATBH_PLAGUELANDS_DIFFICULTY"))
PLAGUELANDS_INTENSITY = get_plaguelands_intensity(os.environ.get("MAATBH_PLAGUELANDS_INTENSITY"))
PLAGUELANDS_MIN_CONTAMINATION_SHARE = config_non_negative_float("plaguelands_min_contamination_share", 0.5)
PLAGUELANDS_CHECK_MINUTES = config_non_negative_float("plaguelands_check_minutes", 10)
# With no CLEAR for this long the hero can't beat this Plague Intensity, so stop spending
# Contamination on it.
PLAGUELANDS_NO_CLEAR_MINUTES = config_non_negative_float("plaguelands_no_clear_minutes", 15)
PLAGUELANDS_DIFFICULTY_ORDER = ("torment", "hell", "nightmare")
PLAGUELANDS_LABEL_TEMPLATE_PATH = "templates/general/plaguelands_contamination.png"
PLAGUELANDS_BLUE_CHEST_TEMPLATE_PATH = "templates/general/chest_plaguelands_blue.png"
PLAGUELANDS_COMMON_CHEST_TEMPLATE_PATH = "templates/general/chest_plaguelands_common.png"
PLAGUELANDS_MATCH_THRESHOLD = 0.85
# Since Ver 1.4.0 the tab is an icon, with the Dungeon tab after it.
PLAGUELANDS_TAB_OFFSET_FROM_DROPDOWN = (68, 36)
# Relative to the "Contamination" label, which only shows on the Plaguelands tab.
# The Plague Intensity arrows: (click point, region to read).
PLAGUELANDS_INTENSITY_ARROWS = {
    "down": ((-23, -180), (-27, -187, -18, -173)),
    "up": ((24, -180), (19, -187, 28, -173)),
}
PLAGUELANDS_INTENSITY_NUMBER_REGION = (-15, -190, 16, -170)
PLAGUELANDS_STAGE_DOT_OFFSET = (1, -100)
PLAGUELANDS_STAGE_NAME_REGION = (-75, -82, 75, -67)
PLAGUELANDS_BAR_REGION = (-127, 16, 128, 18)
PLAGUELANDS_BAR_HSV_LOWER = (125, 60, 50)
PLAGUELANDS_BAR_HSV_UPPER = (160, 255, 255)
PLAGUELANDS_ARROW_BRIGHT_HSV_LOWER = (0, 0, 190)
PLAGUELANDS_ARROW_BRIGHT_HSV_UPPER = (180, 90, 255)
PLAGUELANDS_ARROW_MIN_BRIGHT_PIXELS = 20
PLAGUELANDS_STAGE_NAME_MIN_GREEN_PIXELS = 100
PLAGUELANDS_NUMBER_CHANGED_PIXELS = 15
PLAGUELANDS_MAX_INTENSITY_CLICKS = 30
PLAGUELANDS_OUTSIDE_READS_TO_FINISH = 5
PLAGUELANDS_CHEST_OPEN_COOLDOWN_SECONDS = 5.0
PLAGUELANDS_TAB_RETRY_SECONDS = 10.0
# Shining Rifts (Ver 1.4.0): a Shining Boss on Nightmare or harder leaves a rift to use later. The
# battle bar shows a yellow bolt with "stored/max" above it at its left end, and hides it when none
# is stored. A click sends the hero to break a sealed chest in the rift; then the game brings the
# hero back to the stage, which starts over. So the bot enters early in a stage.
SHINING_RIFT_ENABLED = env_flag("MAATBH_SHINING_RIFT", config_bool("shining_rift_enabled", True))
SHINING_RIFT_BOLT_TEMPLATE_PATH = "templates/general/shining_rift_bolt.png"
SHINING_RIFT_COUNT_SLASH_TEMPLATE_PATH = "templates/general/shining_rift_count_slash.png"
SHINING_RIFT_CHEST_TEMPLATE_PATH = "templates/general/chest_shining_rift.png"
# Only the bolt's own pixels (the template's non-black ones) are compared: monsters walk behind it.
SHINING_RIFT_BOLT_THRESHOLD = 0.88
# A rift's gold ground can pass for the bolt, so the "/" of the count above it must show too.
SHINING_RIFT_COUNT_THRESHOLD = 0.75
# The bolt sits right of the next-stage portal, or in its place when there is none.
SHINING_RIFT_SEARCH_X = (250, 480)
# Where the count's "/" may be, from the bolt's top-left; the bolt bobs a few pixels, the count doesn't.
SHINING_RIFT_COUNT_REGION = (2, -16, 18, 2)
# The whole "stored/max" text, from the "/" template's top-left.
SHINING_RIFT_COUNT_TEXT_REGION = (-5, 0, 12, 10)
SHINING_RIFT_COUNT_CHANGED_PIXELS = 6
SHINING_RIFT_ENTER_WITHIN_SECONDS = config_non_negative_float("shining_rift_enter_within_seconds", 20)
SHINING_RIFT_TIMEOUT_SECONDS = config_non_negative_float("shining_rift_timeout_seconds", 120)
SHINING_RIFT_ENTRY_SECONDS = 6.0
# Skill effects can hide the bolt for about 2 s; in the rift it stays gone.
SHINING_RIFT_GONE_SECONDS = 3.0
SHINING_RIFT_RETURN_SECONDS = 2.0
SHINING_RIFT_RETRY_SECONDS = 600
SHINING_RIFT_MAX_FAILURES = 3
shining_rift_seen_ticks = 0
shining_rift_next_try_at = 0
shining_rift_failures = 0

# Dungeons (Ver 1.4.0): the PORTAL's last tab holds Resource Sanctuary and Gold Smelter. Each entry
# uses one Dungeon Soulstone (crafted in the Cube), so the bot looks every DUNGEON_CHECK_MINUTES and
# runs each dungeon while its hover box says "Enter". A run lasts up to 30 s and ends in a DUNGEON
# RESULTS window; its chests queue in bubbles of their own, and the stage the hero left starts over.
DUNGEONS_ENABLED = env_flag("MAATBH_DUNGEONS", config_bool("dungeons_enabled", False))
DUNGEON_DIFFICULTY = get_dungeon_difficulty(os.environ.get("MAATBH_DUNGEON_DIFFICULTY"))
DUNGEON_LEVEL = get_dungeon_level(os.environ.get("MAATBH_DUNGEON_LEVEL"))
DUNGEON_CHECK_MINUTES = config_non_negative_float("dungeon_check_minutes", 30)
DUNGEON_ENTER_WITHIN_SECONDS = 20
DUNGEON_HARDEST_ORDER = ("torment", "hell", "nightmare", "normal")
DUNGEON_TAB_BANNER_TEMPLATE_PATH = "templates/general/dungeon_tab_banner.png"
DUNGEON_ENTER_HINT_TEMPLATE_PATH = "templates/general/dungeon_enter_hint.png"
DUNGEON_NO_SOULSTONE_TEMPLATE_PATH = "templates/general/dungeon_no_soulstone.png"
DUNGEON_RESULTS_TITLE_TEMPLATE_PATH = "templates/general/dungeon_results_title.png"
DUNGEON_RESULTS_EXIT_TEMPLATE_PATH = "templates/general/dungeon_results_exit.png"
DUNGEON_MATCH_THRESHOLD = 0.85
DUNGEON_HUD_MATCH_THRESHOLD = 0.9
# Offsets from the PORTAL difficulty dropdown's center.
DUNGEON_TAB_OFFSET_FROM_DROPDOWN = (122, 36)
DUNGEONS = {
    "resource": {
        "name": "Resource Sanctuary",
        "orb": (71, 178),
        "number": (72, 211),
        "down": (48, 211),
        "up": (96, 211),
        "hud": "templates/general/dungeon_hud_resource.png",
        "chest": "dungeon_resource",
    },
    "gold": {
        "name": "Gold Smelter",
        "orb": (-69, 258),
        "number": (-68, 291),
        "down": (-92, 291),
        "up": (-44, 291),
        "hud": "templates/general/dungeon_hud_gold.png",
        "chest": "dungeon_gold",
    },
}
DUNGEON_ARROW_REGION = (-5, -7, 6, 8)
DUNGEON_NUMBER_REGION = (-12, -9, 13, 10)
DUNGEON_MAX_LEVEL_CLICKS = 5
DUNGEON_HOVER_WAIT_SECONDS = 2.0
DUNGEON_ENTRY_SECONDS = 6.0
DUNGEON_RUN_TIMEOUT_SECONDS = 75.0
DUNGEON_RESULTS_CLOSE_SECONDS = 6.0
DUNGEON_REENTRY_SECONDS = 3.0
DUNGEON_MAX_RUNS_EACH = 20
dungeon_next_check_at = 0.0
CHEST_BUBBLE_TEMPLATES = {
    "blue": "templates/general/chest_blue.png",
    "common": "templates/general/chest_brown.png",
    "plague_blue": PLAGUELANDS_BLUE_CHEST_TEMPLATE_PATH,
    "plague_common": PLAGUELANDS_COMMON_CHEST_TEMPLATE_PATH,
    "act_boss": ACT_BOSS_CHEST_TEMPLATE,
    "shining_rift": SHINING_RIFT_CHEST_TEMPLATE_PATH,
    "dungeon_resource": "templates/general/chest_dungeon_resource.png",
    "dungeon_gold": "templates/general/chest_dungeon_gold.png",
}
CHEST_BUBBLE_MATCH_THRESHOLD = 0.8
# The dungeon chests' bubbles look a lot like others (0.78 at most), so they need a closer match.
CHEST_BUBBLE_KIND_THRESHOLDS = {"dungeon_resource": 0.9, "dungeon_gold": 0.9}
# Guardrail: once all 104 backpack slots are taken, the game swaps the chest bubbles' art for an
# "INVEN FULL" label. No chest opens then, and Stash All has nowhere to go (the backpack only
# fills up once the stash is full too), so the bot skips both and goes straight to the Cube.
INVENTORY_FULL_LABEL_TEMPLATE_PATH = "templates/general/inventory_full_label.png"
INVENTORY_FULL_MATCH_THRESHOLD = 0.85
# While the Cube can't help (it's off, or found nothing to combine), warn this often.
INVENTORY_FULL_WARN_SECONDS = 600
inventory_full_seen_ticks = 0
inventory_full_warned_at = 0.0
# A bubble's 10 queue squares, relative to its chest: two rows of five.
CHEST_QUEUE_COLUMNS = (-12, -5, 2, 9, 16)
CHEST_QUEUE_ROWS = (14, 20)
CHEST_TOOLTIP_WAIT_SECONDS = 0.6
last_contamination_check_at = 0
plaguelands_started_at = 0
plaguelands_clears = 0
plaguelands_chest_opens = 0
plaguelands_given_up = False
plaguelands_difficulty = None
plaguelands_last_clear_at = 0
plaguelands_outside_reads = 0
plaguelands_last_chest_open_at = 0
plaguelands_last_tab_try_at = 0
STORAGE_STASH_SEARCH_REGION =get_config().get("storage_stash_search_region", "hero_panel")
STORAGE_GRID_ANCHOR_OFFSET_X = config_int("storage_grid_anchor_offset_x", -249)
STORAGE_GRID_ANCHOR_OFFSET_Y = config_int("storage_grid_anchor_offset_y", -295)
STORAGE_GRID_SLOT_WIDTH = config_positive_int("storage_grid_slot_width", 38)
STORAGE_GRID_SLOT_HEIGHT = config_positive_int("storage_grid_slot_height", 38)
STORAGE_GRID_SLOT_GAP_X = config_non_negative_int("storage_grid_slot_gap_x", 2)
STORAGE_GRID_SLOT_GAP_Y = config_non_negative_int("storage_grid_slot_gap_y", 2)
STORAGE_GRID_ROWS = config_positive_int("storage_grid_rows", 7)
STORAGE_GRID_COLS = config_positive_int("storage_grid_cols", 7)
ALWAYS_SAVE_STORAGE_DIAGNOSTICS_ON_FAILURE = config_bool(
    "always_save_storage_diagnostics_on_failure",
    True,
)
STASH_PAGE_ORDER = ("stash_1", "stash_2", "stash_3", "stash_4")
BLUE_ALERT_COOLDOWN_SECONDS = 10
BROWN_LOG_COOLDOWN_SECONDS = 10
NO_CHEST_RESET_SECONDS = 2
last_manual_nav_time = 0

chapter_ambiguous_click_attempts = {}
chapter_ambiguous_attempt_scope_id = 0
chapter_geometry_click_attempts = {}
CHAPTER_ORDER = ["chapter_1", "chapter_2", "chapter_3"]
skipped_routes_this_session = []
coordinate_scaling_status = None
ENABLE_BEEP = env_flag("MAATBH_ENABLE_BEEP", False)
LOG_FILE_NAME = "detection_log.txt"
LOG_FILE = get_base_dir() / LOG_FILE_NAME
# One small line per game event, kept after the bot stops; see stats_log.py.
stats = StatsLog(get_base_dir() / LOGS_FOLDER_NAME)
STATS_SUMMARY_SECONDS = 600.0
# The chest rule fitted from past logs. Nothing acts on it yet: the estimate is written beside
# each clear so the next export can test it.
BLUE_BUDGET_REFILL_SECONDS = 300.0
BLUE_BUDGET_HOLDS = 2.0
stats_budget = BLUE_BUDGET_HOLDS
stats_budget_at = time.time()
stats_last_clear_at = 0.0
stats_last_blue_at = 0.0
stats_last_common_at = 0.0
stats_chores_ended_at = 0.0
stats_chores_seconds = 0.0
stats_frames = 0
stats_summary_at = time.time()
stats_tooltips_saved = set()
HEARTBEAT_LOG_INTERVAL_SECONDS = 30.0
ui_diagnostics_health_status = "UNKNOWN"
ui_diagnostics_suggests_roi_retry = False

mouse_x = 0
mouse_y = 0
last_blue_alert_time = 0
last_brown_log_time = 0
last_non_blue_box_click_time = 0
soulstone_difficulties = set()
# Where the last scan saw each difficulty's soulstones: {difficulty: [(location, slot_center)]}.
soulstone_slots = {}
soulstone_scan_time = 0.0
last_seen_chest_time = 0
last_state = "none"
current_route_index = 0
route_start_time = time.time()
current_cycle_number = 1

GAME_HWND = None

startup_runtime_initialized = False


def now_str():
    return timestamp()


def write_log(message):
    line = sanitize_text_for_output(f"[{now_str()}] {message}")
    safe_print("\n" + line)

    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except (OSError, PermissionError) as e:
        try:
            fallback_dir = get_base_dir() / "debug"
            fallback_dir.mkdir(parents=True, exist_ok=True)
            fallback_path = fallback_dir / "log_write_fallback.txt"
            with open(fallback_path, "a", encoding="utf-8", errors="replace") as f:
                f.write(
                    f"[{now_str()}] detection_log write failed: {type(e).__name__}: {e}\n"
                )
                f.write(line + "\n")
        except Exception:
            pass


configure_visual_detection(
    regions=REGIONS,
    battle_search_region_names=BATTLE_SEARCH_REGION_NAMES,
    preview_region_names=PREVIEW_REGION_NAMES,
    region_colors=REGION_COLORS,
    detection_colors=DETECTION_COLORS,
    match_threshold=MATCH_THRESHOLD,
    boss_warning_confidence_threshold=BOSS_WARNING_CONFIDENCE_THRESHOLD,
    clear_match_threshold=CLEAR_MATCH_THRESHOLD,
    clear_template_path=CLEAR_TEMPLATE_PATH,
    use_expanded_roi_retry=USE_EXPANDED_ROI_RETRY,
    expanded_roi_margin_px=EXPANDED_ROI_MARGIN_PX,
    expanded_roi_scale_factor=EXPANDED_ROI_SCALE_FACTOR,
    expanded_roi_only_on_ui_warning=EXPANDED_ROI_ONLY_ON_UI_WARNING,
    recognition_mode=RECOGNITION_MODE,
    get_ui_retry_state=lambda: (
        ui_diagnostics_suggests_roi_retry,
        ui_diagnostics_health_status,
    ),
    get_mouse_position=lambda: (mouse_x, mouse_y),
    write_log=write_log,
    safe_print=safe_print,
    save_debug_screenshot_callback=maybe_save_debug_screenshot,
    get_debug_dir=get_debug_dir,
)

configure_navigation_visual_observation(
    difficulty_templates=DIFFICULTY_TEMPLATES,
    chapter_templates=CHAPTER_TEMPLATES,
    chapter_order=CHAPTER_ORDER,
    level_match_threshold=LEVEL_MATCH_THRESHOLD,
    level_strong_accept_threshold=LEVEL_STRONG_ACCEPT_THRESHOLD,
    level_dot_green_template=LEVEL_DOT_GREEN_TEMPLATE,
    level_dot_green_match_threshold=LEVEL_DOT_GREEN_MATCH_THRESHOLD,
    level_dot_max_vertical_distance=LEVEL_DOT_MAX_VERTICAL_DISTANCE,
    difficulty_match_threshold=DIFFICULTY_MATCH_THRESHOLD,
    chapter_match_threshold=CHAPTER_MATCH_THRESHOLD,
    chapter_tab_candidate_threshold=CHAPTER_TAB_CANDIDATE_THRESHOLD,
    chapter_tab_cluster_x_tolerance=CHAPTER_TAB_CLUSTER_X_TOLERANCE,
    chapter_tab_cluster_y_tolerance=CHAPTER_TAB_CLUSTER_Y_TOLERANCE,
    chapter_candidate_ambiguity_margin=CHAPTER_CANDIDATE_AMBIGUITY_MARGIN,
    chapter_ambiguous_min_confidence=CHAPTER_AMBIGUOUS_MIN_CONFIDENCE,
    chapter_geometry_fallback_enabled=CHAPTER_GEOMETRY_FALLBACK_ENABLED,
    chapter_geometry_min_confidence=CHAPTER_GEOMETRY_MIN_CONFIDENCE,
    chapter_geometry_require_dynamic_anchor=CHAPTER_GEOMETRY_REQUIRE_DYNAMIC_ANCHOR,
    chapter_geometry_tolerance_px=CHAPTER_GEOMETRY_TOLERANCE_PX,
    selected_level_green_pixel_min=SELECTED_LEVEL_GREEN_PIXEL_MIN,
    selected_level_green_ratio_min=SELECTED_LEVEL_GREEN_RATIO_MIN,
    selected_level_green_hsv_lower=SELECTED_LEVEL_GREEN_HSV_LOWER,
    selected_level_green_hsv_upper=SELECTED_LEVEL_GREEN_HSV_UPPER,
    level_y_position_tolerance_px=LEVEL_Y_POSITION_TOLERANCE_PX,
    route_invariant_allow_selected_evidence=ROUTE_INVARIANT_ALLOW_SELECTED_EVIDENCE,
    route_invariant_level_confidence_floor=ROUTE_INVARIANT_LEVEL_CONFIDENCE_FLOOR,
    route_invariant_green_dot_min_confidence=ROUTE_INVARIANT_GREEN_DOT_MIN_CONFIDENCE,
    route_invariant_require_level_y_ok=ROUTE_INVARIANT_REQUIRE_LEVEL_Y_OK,
    act_ribbon_match_threshold=ACT_RIBBON_MATCH_THRESHOLD,
)


def get_runtime_mode():
    return "exe" if getattr(sys, "frozen", False) else "source"


def get_config_path():
    return get_base_dir() / CONFIG_FILE_NAME


def get_farm_plan_path():
    return get_base_dir() / "farm_plan.json"


def safe_window_rect(hwnd):
    try:
        return win32gui.GetWindowRect(hwnd)
    except Exception as e:
        write_log(f"UI diagnostics unavailable: window rect failed | error={e}")
        return None


def safe_client_rect(hwnd):
    try:
        return win32gui.GetClientRect(hwnd)
    except Exception as e:
        write_log(f"UI diagnostics unavailable: client rect failed | error={e}")
        return None


def safe_client_origin(hwnd):
    try:
        return win32gui.ClientToScreen(hwnd, (0, 0))
    except Exception as e:
        write_log(f"UI diagnostics unavailable: client origin failed | error={e}")
        return None


def rect_size(rect):
    if rect is None:
        return None

    left, top, right, bottom = rect
    return right - left, bottom - top


def format_diag_value(value):
    return "unavailable" if value is None else str(value)


def get_dpi_diagnostics(hwnd):
    diagnostics = {
        "dpi_awareness_attempted": False,
        "process_dpi_awareness": None,
        "process_dpi_aware": None,
        "window_dpi": None,
        "monitor_dpi": None,
        "errors": [],
    }

    try:
        awareness = ctypes.c_int()
        result = ctypes.windll.shcore.GetProcessDpiAwareness(
            0,
            ctypes.byref(awareness)
        )
        diagnostics["process_dpi_awareness"] = (
            f"{awareness.value} (result={result})"
        )
    except Exception as e:
        diagnostics["errors"].append(f"GetProcessDpiAwareness unavailable: {e}")

    try:
        diagnostics["process_dpi_aware"] = bool(ctypes.windll.user32.GetProcessDPIAware())
    except Exception as e:
        diagnostics["errors"].append(f"GetProcessDPIAware unavailable: {e}")

    try:
        diagnostics["window_dpi"] = ctypes.windll.user32.GetDpiForWindow(hwnd)
    except Exception as e:
        diagnostics["errors"].append(f"GetDpiForWindow unavailable: {e}")

    try:
        monitor = win32api.MonitorFromWindow(hwnd, win32con.MONITOR_DEFAULTTONEAREST)
        dpi_x = ctypes.c_uint()
        dpi_y = ctypes.c_uint()
        result = ctypes.windll.shcore.GetDpiForMonitor(
            int(monitor),
            0,
            ctypes.byref(dpi_x),
            ctypes.byref(dpi_y),
        )
        diagnostics["monitor_dpi"] = f"({dpi_x.value}, {dpi_y.value}) (result={result})"
    except Exception as e:
        diagnostics["errors"].append(f"GetDpiForMonitor unavailable: {e}")

    return diagnostics


def get_monitor_diagnostics(hwnd, window_rect):
    diagnostics = {
        "screen_size": None,
        "monitor_count": None,
        "window_monitor": None,
        "negative_window_coords": False,
        "secondary_monitor_inferred": None,
        "errors": [],
    }

    try:
        screen_size = get_screen_size()
        diagnostics["screen_size"] = (screen_size.width, screen_size.height)
    except Exception as e:
        diagnostics["errors"].append(f"pyautogui.size unavailable: {e}")

    try:
        monitors = win32api.EnumDisplayMonitors()
        diagnostics["monitor_count"] = len(monitors)
    except Exception as e:
        monitors = []
        diagnostics["errors"].append(f"EnumDisplayMonitors unavailable: {e}")

    if window_rect is not None:
        left, top, _, _ = window_rect
        diagnostics["negative_window_coords"] = left < 0 or top < 0

    try:
        monitor = win32api.MonitorFromWindow(hwnd, win32con.MONITOR_DEFAULTTONEAREST)
        monitor_info = win32api.GetMonitorInfo(monitor)
        diagnostics["window_monitor"] = {
            "device": monitor_info.get("Device"),
            "monitor": monitor_info.get("Monitor"),
            "work": monitor_info.get("Work"),
            "primary": bool(monitor_info.get("Flags", 0) & 1),
        }
        diagnostics["secondary_monitor_inferred"] = not diagnostics["window_monitor"]["primary"]
    except Exception as e:
        diagnostics["errors"].append(f"MonitorFromWindow/GetMonitorInfo unavailable: {e}")

    if diagnostics["secondary_monitor_inferred"] is None and diagnostics["monitor_count"] is not None:
        diagnostics["secondary_monitor_inferred"] = diagnostics["monitor_count"] > 1 and diagnostics["negative_window_coords"]

    return diagnostics


def get_screenshot_diagnostics(hwnd, window_size, client_size):
    diagnostics = {
        "screenshot_size": None,
        "screenshot_shape": None,
        "mean_brightness": None,
        "warnings": [],
        "error": None,
    }

    try:
        img = capture_window(hwnd)
    except Exception as e:
        diagnostics["error"] = str(e)
        return diagnostics

    if img is None:
        diagnostics["error"] = "capture_window returned None"
        return diagnostics

    height, width = img.shape[:2]
    diagnostics["screenshot_size"] = (width, height)
    diagnostics["screenshot_shape"] = img.shape

    mean_bgr = cv2.mean(img)[:3]
    diagnostics["mean_brightness"] = round(sum(mean_bgr) / 3, 2)

    if width <= 0 or height <= 0:
        diagnostics["warnings"].append("screenshot size is zero")

    if width < 100 or height < 100:
        diagnostics["warnings"].append("screenshot is unexpectedly small")

    if diagnostics["mean_brightness"] <= 1.0:
        diagnostics["warnings"].append("screenshot appears nearly black")

    if window_size is not None:
        window_width, window_height = window_size

        if abs(width - window_width) > 8 or abs(height - window_height) > 8:
            diagnostics["warnings"].append(
                f"screenshot size differs from window size {window_size}"
            )

    if client_size is not None:
        client_width, client_height = client_size

        if width < client_width - 8 or height < client_height - 8:
            diagnostics["warnings"].append(
                f"screenshot smaller than client size {client_size}"
            )

    return diagnostics


def safe_ratio(numerator, denominator):
    if numerator is None or denominator is None or denominator == 0:
        return None

    return round(numerator / denominator, 3)


def parse_dpi_pair(value):
    if value is None:
        return None

    if isinstance(value, tuple) and len(value) >= 2:
        return value[0], value[1]

    if isinstance(value, str) and value.startswith("("):
        try:
            pair_text = value.split(")", 1)[0].strip("(")
            x_text, y_text = pair_text.split(",", 1)
            return int(x_text.strip()), int(y_text.strip())
        except (ValueError, IndexError):
            return None

    return None


def build_ui_health_classification(
    window_size,
    client_size,
    screenshot_info,
    monitor_info,
    dpi_info,
):
    screenshot_size = screenshot_info.get("screenshot_size")
    ratios = {
        "screenshot_width_to_client_width": None,
        "screenshot_height_to_client_height": None,
        "screenshot_width_to_window_width": None,
        "screenshot_height_to_window_height": None,
    }

    if screenshot_size is not None:
        screenshot_width, screenshot_height = screenshot_size

        if client_size is not None:
            client_width, client_height = client_size
            ratios["screenshot_width_to_client_width"] = safe_ratio(
                screenshot_width,
                client_width,
            )
            ratios["screenshot_height_to_client_height"] = safe_ratio(
                screenshot_height,
                client_height,
            )

        if window_size is not None:
            window_width, window_height = window_size
            ratios["screenshot_width_to_window_width"] = safe_ratio(
                screenshot_width,
                window_width,
            )
            ratios["screenshot_height_to_window_height"] = safe_ratio(
                screenshot_height,
                window_height,
            )

    warnings = list(screenshot_info.get("warnings", []))
    error = screenshot_info.get("error")
    mean_brightness = screenshot_info.get("mean_brightness")
    window_dpi = dpi_info.get("window_dpi")
    monitor_dpi = parse_dpi_pair(dpi_info.get("monitor_dpi"))
    scaled_dpi = isinstance(window_dpi, int) and window_dpi not in (0, 96)

    if monitor_dpi is not None and monitor_dpi != (96, 96):
        scaled_dpi = True

    window_ratio_bad = False
    window_width_ratio = ratios["screenshot_width_to_window_width"]
    window_height_ratio = ratios["screenshot_height_to_window_height"]

    if window_width_ratio is not None and abs(window_width_ratio - 1.0) > 0.15:
        window_ratio_bad = True

    if window_height_ratio is not None and abs(window_height_ratio - 1.0) > 0.15:
        window_ratio_bad = True

    client_ratio_suspicious = False
    client_width_ratio = ratios["screenshot_width_to_client_width"]
    client_height_ratio = ratios["screenshot_height_to_client_height"]

    if client_width_ratio is not None and not 0.85 <= client_width_ratio <= 1.25:
        client_ratio_suspicious = True

    if client_height_ratio is not None and not 0.85 <= client_height_ratio <= 1.45:
        client_ratio_suspicious = True

    if error:
        status = "LIKELY_CAPTURE_MISMATCH"
        reason = f"startup screenshot capture failed: {error}"
    elif any("zero" in warning or "small" in warning or "black" in warning for warning in warnings):
        status = "LIKELY_CAPTURE_MISMATCH"
        reason = "; ".join(warnings)
    elif window_ratio_bad:
        if scaled_dpi:
            status = "LIKELY_DPI_SCALE_MISMATCH"
            reason = "screenshot/window size ratios are outside tolerance while DPI suggests scaling"
        else:
            status = "LIKELY_CAPTURE_MISMATCH"
            reason = "screenshot/window size ratios are outside tolerance"
    elif client_ratio_suspicious:
        status = "WARNING"
        reason = "screenshot/client size ratios are unusual; window borders can explain mild differences"
    elif scaled_dpi:
        status = "WARNING"
        reason = "DPI suggests Windows scaling, but capture/window sizes are within tolerance"
    elif monitor_info.get("negative_window_coords") or monitor_info.get("secondary_monitor_inferred"):
        status = "LIKELY_MULTI_MONITOR_COORDINATE_CASE"
        reason = "window appears to be on a secondary or negative-coordinate monitor; dimensions look usable"
    elif screenshot_size is None or window_size is None:
        status = "UNKNOWN"
        reason = "not enough screenshot/window data to classify"
    elif mean_brightness is None:
        status = "UNKNOWN"
        reason = "not enough brightness data to classify"
    else:
        status = "OK"
        reason = "screenshot/window sizes are within tolerance"

    notes = []

    if warnings:
        notes.extend(warnings)

    if scaled_dpi:
        notes.append(
            f"scaled_dpi_detected window_dpi={format_diag_value(window_dpi)} "
            f"monitor_dpi={format_diag_value(dpi_info.get('monitor_dpi'))}"
        )

    if monitor_info.get("negative_window_coords"):
        notes.append("negative window coordinates detected")

    if monitor_info.get("secondary_monitor_inferred"):
        notes.append("secondary monitor inferred")

    return {
        "status": status,
        "reason": reason,
        "ratios": ratios,
        "notes": notes,
    }


def write_ui_diagnostics_file(lines):
    try:
        debug_dir = get_debug_dir()
        debug_dir.mkdir(parents=True, exist_ok=True)
        diagnostics_path = debug_dir / "ui_diagnostics.txt"

        with open(diagnostics_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
            f.write("\n")

        write_log(f"UI diagnostics file written | path={diagnostics_path}")
    except Exception as e:
        write_log(f"UI diagnostics file write failed | error={e}")


def log_ui_coordinate_diagnostics(hwnd, title):
    global ui_diagnostics_health_status
    global ui_diagnostics_suggests_roi_retry

    window_rect = safe_window_rect(hwnd)
    client_rect = safe_client_rect(hwnd)
    client_origin = safe_client_origin(hwnd)
    window_size = rect_size(window_rect)
    client_size = rect_size(client_rect)
    monitor_info = get_monitor_diagnostics(hwnd, window_rect)
    dpi_info = get_dpi_diagnostics(hwnd)
    screenshot_info = get_screenshot_diagnostics(hwnd, window_size, client_size)
    scaling_info = update_coordinate_scaling_status(
        hwnd,
        screenshot_size=screenshot_info.get("screenshot_size"),
        client_size=client_size,
        reason="startup_ui_diagnostics",
    )
    health_info = build_ui_health_classification(
        window_size,
        client_size,
        screenshot_info,
        monitor_info,
        dpi_info,
    )
    health_ratios = health_info["ratios"]
    ui_diagnostics_health_status = health_info["status"]
    ui_diagnostics_suggests_roi_retry = health_info["status"] in {
        "WARNING",
        "LIKELY_DPI_SCALE_MISMATCH",
        "LIKELY_CAPTURE_MISMATCH",
        "LIKELY_MULTI_MONITOR_COORDINATE_CASE",
    }

    lines = [
        "MAA-TBH UI/coordinate diagnostics",
        f"timestamp={now_str()}",
        f"mode={get_runtime_mode()}",
        f"base_dir={get_base_dir()}",
        f"debug_dir={get_debug_dir()}",
        f"log_path={LOG_FILE}",
        f"window_handle={hwnd}",
        f"window_title={title}",
        f"window_rect={format_diag_value(window_rect)}",
        f"window_size={format_diag_value(window_size)}",
        f"client_rect={format_diag_value(client_rect)}",
        f"client_size={format_diag_value(client_size)}",
        f"client_origin_screen={format_diag_value(client_origin)}",
        f"screen_size={format_diag_value(monitor_info['screen_size'])}",
        f"monitor_count={format_diag_value(monitor_info['monitor_count'])}",
        f"window_monitor={format_diag_value(monitor_info['window_monitor'])}",
        f"negative_window_coords={monitor_info['negative_window_coords']}",
        f"secondary_monitor_inferred={format_diag_value(monitor_info['secondary_monitor_inferred'])}",
        f"dpi_awareness_attempted={dpi_info['dpi_awareness_attempted']}",
        f"process_dpi_awareness={format_diag_value(dpi_info['process_dpi_awareness'])}",
        f"process_dpi_aware={format_diag_value(dpi_info['process_dpi_aware'])}",
        f"window_dpi={format_diag_value(dpi_info['window_dpi'])}",
        f"monitor_dpi={format_diag_value(dpi_info['monitor_dpi'])}",
        f"screenshot_size={format_diag_value(screenshot_info['screenshot_size'])}",
        f"screenshot_shape={format_diag_value(screenshot_info['screenshot_shape'])}",
        f"screenshot_mean_brightness={format_diag_value(screenshot_info['mean_brightness'])}",
        f"coordinate_scaling_active={format_diag_value(scaling_info.get('active'))}",
        f"coordinate_scaling_reason={format_diag_value(scaling_info.get('reason'))}",
        f"coordinate_scaling_scale_x={format_diag_value(scaling_info.get('scale_x'))}",
        f"coordinate_scaling_scale_y={format_diag_value(scaling_info.get('scale_y'))}",
        f"health_status={health_info['status']}",
        f"health_reason={health_info['reason']}",
        (
            "ratio_screenshot_width_to_client_width="
            f"{format_diag_value(health_ratios['screenshot_width_to_client_width'])}"
        ),
        (
            "ratio_screenshot_height_to_client_height="
            f"{format_diag_value(health_ratios['screenshot_height_to_client_height'])}"
        ),
        (
            "ratio_screenshot_width_to_window_width="
            f"{format_diag_value(health_ratios['screenshot_width_to_window_width'])}"
        ),
        (
            "ratio_screenshot_height_to_window_height="
            f"{format_diag_value(health_ratios['screenshot_height_to_window_height'])}"
        ),
    ]

    if screenshot_info["error"]:
        lines.append(f"screenshot_error={screenshot_info['error']}")

    for warning in screenshot_info["warnings"]:
        lines.append(f"screenshot_warning={warning}")

    for error in monitor_info["errors"]:
        lines.append(f"monitor_info_note={error}")

    for error in dpi_info["errors"]:
        lines.append(f"dpi_info_note={error}")

    for note in health_info["notes"]:
        lines.append(f"health_note={note}")

    write_log(
        "UI diagnostics summary | "
        f"screen_size={format_diag_value(monitor_info['screen_size'])} | "
        f"window_rect={format_diag_value(window_rect)} | "
        f"client_size={format_diag_value(client_size)} | "
        f"screenshot_size={format_diag_value(screenshot_info['screenshot_size'])} | "
        f"window_dpi={format_diag_value(dpi_info['window_dpi'])} | "
        f"negative_window_coords={monitor_info['negative_window_coords']} | "
        f"secondary_monitor_inferred={format_diag_value(monitor_info['secondary_monitor_inferred'])}"
    )
    log_coordinate_scaling_status(scaling_info)

    if monitor_info["negative_window_coords"]:
        write_log(
            "Negative-coordinate monitor setup detected | "
            f"fail_safe_margin_px={MOUSE_FAIL_SAFE_MARGIN_PX}"
        )

    write_log(
        "UI diagnostics health | "
        f"status={health_info['status']} | "
        f"reason={health_info['reason']} | "
        "ratios="
        f"sw/cw={format_diag_value(health_ratios['screenshot_width_to_client_width'])}, "
        f"sh/ch={format_diag_value(health_ratios['screenshot_height_to_client_height'])}, "
        f"sw/ww={format_diag_value(health_ratios['screenshot_width_to_window_width'])}, "
        f"sh/wh={format_diag_value(health_ratios['screenshot_height_to_window_height'])}"
    )
    write_log(
        "Expanded ROI retry status | "
        f"configured={USE_EXPANDED_ROI_RETRY} | "
        f"active_reason={format_diag_value(get_expanded_roi_retry_reason())} | "
        f"only_on_ui_warning={EXPANDED_ROI_ONLY_ON_UI_WARNING} | "
        f"margin_px={EXPANDED_ROI_MARGIN_PX} | "
        f"scale_factor={EXPANDED_ROI_SCALE_FACTOR:.2f} | "
        f"level_y_tolerance_px={LEVEL_Y_POSITION_TOLERANCE_PX}"
    )

    for warning in screenshot_info["warnings"]:
        write_log(f"UI diagnostics warning | {warning}")

    if screenshot_info["error"]:
        write_log(f"UI diagnostics warning | screenshot capture failed | error={screenshot_info['error']}")

    write_ui_diagnostics_file(lines)


def log_app_start_boundary():
    write_log(
        "\n"
        "############################################################\n"
        "#################### MAA-TBH APP START ####################\n"
        f"version={APP_VERSION}\n"
        f"build_time={build_time()}\n"
        f"timestamp={now_str()}\n"
        f"mode={get_runtime_mode()}\n"
        f"base_dir={get_base_dir()}\n"
        f"log_path={LOG_FILE}\n"
        f"debug_path={get_debug_dir()}\n"
        f"config_path={get_config_path()}\n"
        f"farm_plan_path={get_farm_plan_path()}\n"
        "############################################################"
    )


def log_console_encoding_status():
    stdout = getattr(sys, "stdout", None)
    stderr = getattr(sys, "stderr", None)
    write_log(
        "Console encoding status | "
        f"stdout={getattr(stdout, 'encoding', None)} | "
        f"stderr={getattr(stderr, 'encoding', None)} | "
        f"PYTHONIOENCODING={os.environ.get('PYTHONIOENCODING')}"
    )


def format_effective_thresholds_for_log():
    keys = [
        "difficulty_anchor_accept",
        "difficulty_tab_accept",
        "chapter_candidate_click",
        "chapter_verify_accept",
        "level_strong_accept",
        "level_cautious_accept",
        "level_ignore_below",
        "white_dot_accept",
        "green_dot_after_click_accept",
        "clear_accept",
        "boss_warning_accept",
        "blue_chest_accept",
        "blue_chest_with_log_accept",
        "brown_chest_accept",
        "chest_match",
        "chapter_tab_candidate",
        "chapter_match",
        "difficulty",
        "level_dot_white",
        "level_dot_green",
        "boss_warning",
        "clear_match",
    ]

    parts = []

    for key in keys:
        value = EFFECTIVE_RECOGNITION_THRESHOLDS.get(key)

        if value is None:
            continue

        try:
            parts.append(f"{key}={float(value):.2f}")
        except (TypeError, ValueError):
            parts.append(f"{key}={value}")

    return ", ".join(parts)


def log_recognition_profile_startup():
    write_log(
        "Recognition profile active | "
        f"mode={RECOGNITION_MODE} | "
        f"effective_thresholds={format_effective_thresholds_for_log()}"
    )

    if RECOGNITION_MODE == "aggressive":
        write_log(
            "Aggressive Recognition Mode may improve matching on scaled displays "
            "or weak templates, but can increase the chance of wrong chapter/level "
            "selection. Use for testing and export a Debug ZIP if behavior is incorrect."
        )

    write_log(
        "Recognition safety | "
        f"level_strong_accept={LEVEL_STRONG_ACCEPT_THRESHOLD:.2f} | "
        f"chapter_ambiguous_click_verify_enabled={CHAPTER_AMBIGUOUS_CLICK_VERIFY_ENABLED} | "
        f"chapter_ambiguous_click_max_attempts={CHAPTER_AMBIGUOUS_CLICK_MAX_ATTEMPTS} | "
        f"chapter_ambiguous_min_confidence={CHAPTER_AMBIGUOUS_MIN_CONFIDENCE:.2f} | "
        f"route_invariant_allow_selected_evidence={ROUTE_INVARIANT_ALLOW_SELECTED_EVIDENCE} | "
        f"route_invariant_level_confidence_floor={ROUTE_INVARIANT_LEVEL_CONFIDENCE_FLOOR:.2f} | "
        f"route_invariant_green_dot_min_confidence={ROUTE_INVARIANT_GREEN_DOT_MIN_CONFIDENCE:.2f} | "
        f"route_invariant_require_level_y_ok={ROUTE_INVARIANT_REQUIRE_LEVEL_Y_OK} | "
        f"mouse_parking_enabled={MOUSE_PARKING_ENABLED} | "
        f"mouse_parking_wait={MOUSE_PARKING_WAIT_SECONDS:.2f}s | "
        f"mouse_parking_chapter={MOUSE_PARKING_BEFORE_CHAPTER_DETECTION} | "
        f"mouse_parking_difficulty={MOUSE_PARKING_BEFORE_DIFFICULTY_DETECTION} | "
        f"mouse_parking_level={MOUSE_PARKING_BEFORE_LEVEL_DETECTION} | "
        f"mouse_parking_mode={MOUSE_PARKING_MODE} | "
        f"mouse_parking_fail_safe_relocate_enabled={MOUSE_PARKING_FAIL_SAFE_RELOCATE_ENABLED} | "
        f"mouse_parking_fail_safe_min_screen_margin_px={MOUSE_PARKING_FAIL_SAFE_MIN_SCREEN_MARGIN_PX} | "
        f"mouse_parking_fallback_static=({MOUSE_PARKING_FALLBACK_STATIC_X},{MOUSE_PARKING_FALLBACK_STATIC_Y}) | "
        f"mouse_fail_safe_margin_px={MOUSE_FAIL_SAFE_MARGIN_PX} | "
        f"mouse_movement_fail_safe_policy={MOUSE_MOVEMENT_FAIL_SAFE_POLICY} | "
        f"navigation_failure_policy={NAVIGATION_FAILURE_POLICY} | "
        f"max_consecutive_navigation_skips={MAX_CONSECUTIVE_NAVIGATION_SKIPS} | "
        f"open_all_boxes_on_same_level={OPEN_ALL_BOXES_ON_SAME_LEVEL} | "
        f"has_rune_of_opening={HAS_RUNE_OF_OPENING} | "
        f"use_soulstones_for_act_bosses={USE_SOULSTONES_FOR_ACT_BOSSES} | "
        f"soulstone_title_difficulties={sorted(SOULSTONE_TITLE_TEMPLATES) if isinstance(SOULSTONE_TITLE_TEMPLATES, dict) else 'invalid'} | "
        f"act_boss_fight_timeout={ACT_BOSS_FIGHT_TIMEOUT_SECONDS:.0f}s | "
        f"act_boss_max_attempts={ACT_BOSS_MAX_ATTEMPTS} | "
        f"act_boss_use_all_soulstones={ACT_BOSS_USE_ALL_SOULSTONES} | "
        f"auto_synthesis_enabled={AUTO_SYNTHESIS_ENABLED} | "
        f"shining_rift_enabled={SHINING_RIFT_ENABLED} | "
        f"dungeons_enabled={DUNGEONS_ENABLED} | dungeon_difficulty={DUNGEON_DIFFICULTY} | "
        f"dungeon_level={DUNGEON_LEVEL} | "
        f"non_blue_box_click_cooldown={NON_BLUE_BOX_CLICK_COOLDOWN_SECONDS:.2f}s | "
        f"recover_orphan_blue_chest_before_boss={RECOVER_ORPHAN_BLUE_CHEST_BEFORE_BOSS} | "
        f"orphan_blue_chest_confirm_cycles={ORPHAN_BLUE_CHEST_CONFIRM_CYCLES} | "
        f"orphan_blue_chest_near_threshold_margin={ORPHAN_BLUE_CHEST_NEAR_THRESHOLD_MARGIN:.2f} | "
        f"move_backpack_to_storage_after_non_blue_box={MOVE_BACKPACK_TO_STORAGE_AFTER_NON_BLUE_BOX} | "
        f"auto_switch_stash_when_full={AUTO_SWITCH_STASH_WHEN_FULL} | "
        f"max_stash_pages_to_scan={MAX_STASH_PAGES_TO_SCAN} | "
        f"stack_stash_after_transfer={STACK_STASH_AFTER_TRANSFER} | "
        f"stash_stack_pages={get_stash_stack_pages()} | "
        f"stash_last_slot_blank_threshold={STASH_LAST_SLOT_BLANK_THRESHOLD:.2f} | "
        f"sort_stash_before_full_check={SORT_STASH_BEFORE_FULL_CHECK} | "
        f"post_stash_sort_wait={POST_STASH_SORT_WAIT_SECONDS:.2f}s | "
        f"storage_grid=offset({STORAGE_GRID_ANCHOR_OFFSET_X},{STORAGE_GRID_ANCHOR_OFFSET_Y}) "
        f"slot({STORAGE_GRID_SLOT_WIDTH}x{STORAGE_GRID_SLOT_HEIGHT}) "
        f"gap({STORAGE_GRID_SLOT_GAP_X},{STORAGE_GRID_SLOT_GAP_Y}) "
        f"rows={STORAGE_GRID_ROWS} cols={STORAGE_GRID_COLS} | "
        f"always_save_storage_diagnostics_on_failure={ALWAYS_SAVE_STORAGE_DIAGNOSTICS_ON_FAILURE} | "
        "post-click level verification remains enabled | "
        "blue reward route-advance logic unchanged"
    )


def add_template_spec(specs, seen_paths, name, path):
    if not path:
        return

    if path in seen_paths:
        return

    seen_paths.add(path)
    specs.append({
        "name": name,
        "path": path,
    })


def get_startup_template_specs():
    specs = []
    seen_paths = set()

    add_template_spec(specs, seen_paths, "general:blue_chest", "templates/general/chest_blue.png")
    add_template_spec(specs, seen_paths, "general:brown_chest", "templates/general/chest_brown.png")
    add_template_spec(specs, seen_paths, "general:act_boss_chest", ACT_BOSS_CHEST_TEMPLATE)
    if isinstance(SOULSTONE_ICON_TEMPLATES, list):
        for index, path in enumerate(SOULSTONE_ICON_TEMPLATES, start=1):
            add_template_spec(specs, seen_paths, f"general:soulstone_icon_{index}", path)

    if isinstance(SOULSTONE_TITLE_TEMPLATES, dict):
        for difficulty, path in SOULSTONE_TITLE_TEMPLATES.items():
            add_template_spec(specs, seen_paths, f"general:soulstone_title_{difficulty}", path)
    add_template_spec(specs, seen_paths, "general:boss_warning_text", "templates/general/boss_warning_text.png")
    add_template_spec(specs, seen_paths, "general:task_clear", CLEAR_TEMPLATE_PATH)
    add_template_spec(specs, seen_paths, "general:level_dot_white", LEVEL_DOT_WHITE_TEMPLATE)
    add_template_spec(specs, seen_paths, "general:level_dot_green", LEVEL_DOT_GREEN_TEMPLATE)
    add_template_spec(specs, seen_paths, "general:backpack_to_storage_button", "templates/general/backpack_to_storage_button.png")
    add_template_spec(specs, seen_paths, "general:storage_anchor", STORAGE_ANCHOR_TEMPLATE)
    add_template_spec(specs, seen_paths, "general:stash_sort", STASH_SORT_TEMPLATE)
    add_template_spec(specs, seen_paths, "general:stash_blank_slot", STASH_BLANK_TEMPLATE)
    add_template_spec(specs, seen_paths, "general:mouse_rest_hero_title", MOUSE_REST_TEMPLATE_PATH)
    add_template_spec(specs, seen_paths, "general:panels_hidden_button", PANELS_HIDDEN_BUTTON_TEMPLATE_PATH)
    add_template_spec(specs, seen_paths, "general:plaguelands_contamination", PLAGUELANDS_LABEL_TEMPLATE_PATH)
    add_template_spec(specs, seen_paths, "general:plaguelands_blue_chest", PLAGUELANDS_BLUE_CHEST_TEMPLATE_PATH)
    add_template_spec(specs, seen_paths, "general:plaguelands_common_chest", PLAGUELANDS_COMMON_CHEST_TEMPLATE_PATH)
    add_template_spec(specs, seen_paths, "general:shining_rift_bolt", SHINING_RIFT_BOLT_TEMPLATE_PATH)
    add_template_spec(specs, seen_paths, "general:shining_rift_count_slash", SHINING_RIFT_COUNT_SLASH_TEMPLATE_PATH)
    add_template_spec(specs, seen_paths, "general:shining_rift_chest", SHINING_RIFT_CHEST_TEMPLATE_PATH)
    add_template_spec(specs, seen_paths, "general:inventory_full_label", INVENTORY_FULL_LABEL_TEMPLATE_PATH)
    for name, path in (
        ("dungeon_tab_banner", DUNGEON_TAB_BANNER_TEMPLATE_PATH),
        ("dungeon_enter_hint", DUNGEON_ENTER_HINT_TEMPLATE_PATH),
        ("dungeon_no_soulstone", DUNGEON_NO_SOULSTONE_TEMPLATE_PATH),
        ("dungeon_results_title", DUNGEON_RESULTS_TITLE_TEMPLATE_PATH),
        ("dungeon_results_exit", DUNGEON_RESULTS_EXIT_TEMPLATE_PATH),
        ("dungeon_hud_resource", DUNGEONS["resource"]["hud"]),
        ("dungeon_hud_gold", DUNGEONS["gold"]["hud"]),
        ("chest_dungeon_resource", CHEST_BUBBLE_TEMPLATES["dungeon_resource"]),
        ("chest_dungeon_gold", CHEST_BUBBLE_TEMPLATES["dungeon_gold"]),
        ("goblin_coin_pure", GOBLIN_COIN_TEMPLATE_PATH),
        ("cube_mode_alchemy", CUBE_MODE_ALCHEMY_TEMPLATE_PATH),
        ("alchemy_warning_text", ALCHEMY_WARNING_TEXT_TEMPLATE_PATH),
        ("alchemy_confirm", ALCHEMY_CONFIRM_TEMPLATE_PATH),
    ):
        add_template_spec(specs, seen_paths, f"general:{name}", path)
    for name, path in (
        ("cube_title", CUBE_TITLE_TEMPLATE_PATH),
        ("cube_mode_synthesis", CUBE_MODE_SYNTHESIS_TEMPLATE_PATH),
        ("cube_include_stash_on", CUBE_INCLUDE_STASH_ON_TEMPLATE_PATH),
        ("item_lock_badge", ITEM_LOCK_BADGE_TEMPLATE_PATH),
        ("item_lock_badge_mask", ITEM_LOCK_BADGE_MASK_PATH),
        ("stash_take_all", STASH_TAKE_ALL_TEMPLATE_PATH),
        ("backpack_sort", BACKPACK_SORT_TEMPLATE_PATH),
    ) + tuple((f"cube_fill_{category}", path) for category, path in CUBE_FILL_ICON_TEMPLATE_PATHS.items()):
        add_template_spec(specs, seen_paths, f"general:{name}", path)

    if isinstance(STASH_TAB_TEMPLATES, dict):
        for stash_name, path in STASH_TAB_TEMPLATES.items():
            add_template_spec(specs, seen_paths, f"general:{stash_name}", path)

    if isinstance(STASH_TAB_SELECTED_TEMPLATES, dict):
        for stash_name, path in STASH_TAB_SELECTED_TEMPLATES.items():
            add_template_spec(specs, seen_paths, f"general:{stash_name}_selected", path)

    for difficulty, templates in DIFFICULTY_TEMPLATES.items():
        for role, path in templates.items():
            add_template_spec(
                specs,
                seen_paths,
                f"difficulty:{difficulty}:{role}",
                path
            )

    for chapter, templates in CHAPTER_TEMPLATES.items():
        for role, path in templates.items():
            add_template_spec(
                specs,
                seen_paths,
                f"chapter:{chapter}:{role}",
                path
            )

    for index, route in enumerate(ROUTE, start=1):
        route_name = route.get("name", f"Route {index}")
        level = route.get("level", "unknown_level")
        add_template_spec(
            specs,
            seen_paths,
            f"route:{route_name}:{level}",
            route.get("level_template")
        )

    return specs


def log_startup_template_check():
    specs = get_startup_template_specs()
    ok_count = 0
    missing = []
    load_failed = []

    for spec in specs:
        result = check_template_loadable(spec["path"])
        status = result["status"]

        if status == "ok":
            ok_count += 1
            continue

        issue = {
            "name": spec["name"],
            "path": spec["path"],
            "result": result,
        }

        if status == "missing":
            missing.append(issue)
        else:
            load_failed.append(issue)

    write_log(
        "TEMPLATE CHECK SUMMARY | "
        f"total={len(specs)} | "
        f"ok={ok_count} | "
        f"missing={len(missing)} | "
        f"failed_to_load={len(load_failed)}"
    )

    for issue in missing:
        result = issue["result"]
        write_log(
            "TEMPLATE CHECK ISSUE | "
            f"name={issue['name']} | "
            f"expected_path={result['expected_path']} | "
            "reason=missing file | "
            f"checked_paths={'; '.join(result['checked_paths'])}"
        )

    for issue in load_failed:
        result = issue["result"]
        write_log(
            "TEMPLATE CHECK ISSUE | "
            f"name={issue['name']} | "
            f"expected_path={result['expected_path']} | "
            "reason=load failed | "
            f"existing_paths={'; '.join(result.get('existing_paths', []))}"
        )


def log_chest_tier_breakpoint_validation():
    table_summary = ", ".join(
        (
            f"tier{item['chest_tier']}={item['difficulty']} "
            f"{item['chapter']} {item['level']}"
        )
        for item in CHEST_TIER_BREAKPOINTS
    )
    write_log(f"Chest tier breakpoint table | {table_summary}")

    sample_routes = [
        ("normal", "chapter_1", "1-1"),
        ("normal", "chapter_1", "1-4"),
        ("normal", "chapter_1", "1-8"),
        ("normal", "chapter_2", "2-3"),
        ("normal", "chapter_2", "2-8"),
        ("normal", "chapter_3", "3-8"),
        ("nightmare", "chapter_1", "1-9"),
        ("nightmare", "chapter_3", "3-5"),
        ("hell", "chapter_1", "1-1"),
        ("hell", "chapter_2", "2-5"),
        ("torment", "chapter_1", "1-3"),
        ("torment", "chapter_3", "3-1"),
    ]

    for difficulty, chapter, level in sample_routes:
        tier = get_chest_tier_for_route(difficulty, chapter, level)
        tier_label = "base" if tier is None else f"tier{tier}"
        write_log(
            f"Chest tier sample check | "
            f"route={difficulty} {chapter} {level} | tier={tier_label}"
        )


def route_marker_line(route_index, route, cycle_number=None):
    if cycle_number is None:
        cycle_number = current_cycle_number

    return (
        f"cycle={cycle_number} | "
        f"route_index={route_index + 1}/{len(ROUTE)} | "
        f"{route['name']} | {route['difficulty']} | "
        f"{route['chapter']} | {route['level']}"
    )


def log_session_start_marker(input_mode):
    write_log(
        "============================================================\n"
        f"[SESSION START] {now_str()} | routes={len(ROUTE)} | input_mode={input_mode}\n"
        "============================================================"
    )


def log_cycle_start_marker():
    write_log(
        "------------------------------------------------------------\n"
        f"[CYCLE {current_cycle_number} START] full route-list loop begins | routes={len(ROUTE)}\n"
        "------------------------------------------------------------"
    )


def log_cycle_wrap_marker(completed_cycle):
    write_log(
        "------------------------------------------------------------\n"
        f"[CYCLE {completed_cycle} END] completed full route-list loop\n"
        f"[CYCLE {current_cycle_number} START] full route-list loop begins | routes={len(ROUTE)}\n"
        "------------------------------------------------------------"
    )


def log_route_start_marker(route_index, route):
    no_chest_retries, total_clears, source = get_no_chest_policy_for_current_route()
    write_log(
        "================ ROUTE START =================\n"
        f"{route_marker_line(route_index, route)}\n"
        f"no_chest_retries={no_chest_retries} | "
        f"total_no_chest_clears={total_clears} | source={source}\n"
        "=============================================="
    )


def log_detector_retry_marker(reason):
    route = get_current_route()
    _, total_clears, _ = get_no_chest_policy_for_current_route()
    write_log(
        "================ DETECTOR RETRY ==============\n"
        f"{route_marker_line(current_route_index, route)}\n"
        f"reason={reason} | count={state_memory.no_chest_trial_count}/{total_clears}\n"
        "no route navigation; resetting detector state only\n"
        "=============================================="
    )


def log_route_advance_marker(
    previous_index,
    previous_route,
    next_index,
    next_route,
    reason,
    previous_cycle=None,
    next_cycle=None,
):
    write_log(
        "================ ROUTE ADVANCE ===============\n"
        f"from: {route_marker_line(previous_index, previous_route, previous_cycle)}\n"
        f"to:   {route_marker_line(next_index, next_route, next_cycle)}\n"
        f"reason={reason}\n"
        "=============================================="
    )


def log_navigation_failed_marker(reason):
    route = get_current_route()
    write_log(
        "================ NAVIGATION FAILED ===========\n"
        f"{route_marker_line(current_route_index, route)}\n"
        f"reason={reason}\n"
        "bot paused; no more scroll search\n"
        "=============================================="
    )


def alert_blue_chest(detection):
    global last_blue_alert_time

    current_time = time.time()

    if current_time - last_blue_alert_time < BLUE_ALERT_COOLDOWN_SECONDS:
        return

    last_blue_alert_time = current_time

    msg = (
        f"BLUE chest detected | "
        f"confidence={detection['confidence']:.2f} | "
        f"location={detection['center_full']} | "
        f"region={detection['region_name']}"
    )

    write_log(msg)

    if ENABLE_BEEP:
        winsound.Beep(1200, 300)
        winsound.Beep(1500, 300)


def log_brown_chest(detection):
    global last_brown_log_time

    current_time = time.time()

    if current_time - last_brown_log_time < BROWN_LOG_COOLDOWN_SECONDS:
        return

    last_brown_log_time = current_time

    msg = (
        f"Brown chest detected | "
        f"confidence={detection['confidence']:.2f} | "
        f"location={detection['center_full']} | "
        f"region={detection['region_name']}"
    )

    write_log(msg)


def get_non_blue_box_open_guard_reason(clear_visible=False):
    if not OPEN_ALL_BOXES_ON_SAME_LEVEL:
        return "disabled_by_config"

    if GAME_HWND is None:
        return "game_window_unavailable"

    if bot_state not in {STATE_LOOK_FOR_BOSS, STATE_LOOK_FOR_BLUE_DROP}:
        return f"state_not_same_level_observation:{bot_state}"

    if clear_visible:
        return "clear_screen_visible"

    if state_memory.blue_drop_handled_this_route:
        return "blue_drop_already_handled"

    if state_memory.post_clear_wait_started_at > 0:
        return "post_clear_reward_wait_active"

    if state_memory.reward_navigation_interruption is not None:
        return "reward_navigation_interruption_active"

    return None


def open_queued_chests(hwnd, local_x, local_y, chest_type):
    """
    Open every queued chest in one action. Chests wait in a bubble whose squares
    count the queue: right-clicking the bubble opens all chests of that type, and
    with the Rune of Opening, Space opens all chests of every type.
    """
    global goblin_coins_expected

    # Gold Smelter chests give Goblin Coins: the next stash pass looks through the whole backpack.
    if chest_type == "dungeon_gold" or gold_chest_bubble_shown(capture_window(hwnd)):
        goblin_coins_expected = True

    if HAS_RUNE_OF_OPENING:
        write_log(f"Opening all queued chests with Space (Rune of Opening) | trigger={chest_type}")
        return input_controller.press_window_key(hwnd, "space", label=f"open_all_chests_{chest_type}")

    write_log(
        f"Opening all queued {chest_type} chests with right-click | "
        f"center=({local_x}, {local_y})"
    )
    return click_window_point(
        hwnd,
        local_x,
        local_y,
        label=f"open_all_{chest_type}_chests",
        button="right",
    )


def click_non_blue_box_once(hwnd, detections):
    non_blue_detections = [d for d in detections if d.get("type") != "blue"]

    if not non_blue_detections:
        write_log("NON-BLUE BOX CLICK SKIPPED: no non-blue box detection available.")
        return False

    best_box = max(non_blue_detections, key=lambda d: d["confidence"])
    box_type = best_box.get("type", "non_blue")
    center_x, center_y = best_box["center_full"]
    box_w, box_h = best_box["size"]
    box_left = center_x - box_w // 2
    box_right = center_x + box_w // 2
    box_top = center_y - box_h // 2
    box_bottom = center_y + box_h // 2
    local_x = int(center_x)
    local_y = int(center_y)

    write_log(
        f"Opening same-level non-blue box | "
        f"type={box_type} | confidence={best_box['confidence']:.2f} | "
        f"center=({local_x}, {local_y}) | "
        f"box=({box_left},{box_top})-({box_right},{box_bottom}) | "
        f"region={best_box.get('region_name')}"
    )

    queued = queued_chests(capture_window(hwnd))
    click_ok = open_queued_chests(hwnd, local_x, local_y, box_type)

    if not click_ok:
        write_log(
            f"NON-BLUE BOX CLICK FAILED safely | "
            f"type={box_type} | center=({local_x}, {local_y})"
        )
        return False

    stats_common(queued)
    time.sleep(0.25)
    write_log(
        f"Same-level non-blue box click completed; staying on current route | "
        f"type={box_type} | center=({local_x}, {local_y})"
    )
    return True


def maybe_open_non_blue_boxes_same_level(detections, clear_visible=False):
    global last_non_blue_box_click_time

    if not detections:
        return False

    blue_candidate = classify_best_blue_chest_candidate(detections)

    if blue_candidate["visible"] and blue_candidate["blocks_non_blue"]:
        reason = (
            "accepted_blue_chest_priority"
            if blue_candidate["status"] == "accepted"
            else "recoverable_orphan_blue_chest_priority"
        )
        write_log(
            f"Same-level non-blue box open skipped | reason={reason} | "
            f"blue_status={blue_candidate['status']} | "
            f"blue_confidence={blue_candidate['confidence']:.2f} | "
            f"accept_threshold={blue_candidate['accept_threshold']:.2f} | "
            f"near_threshold={blue_candidate['near_threshold']:.2f} | "
            f"orphan_recovery_tracking={blue_candidate['orphan_recovery_tracking']}"
        )
        return False

    if blue_candidate["visible"]:
        write_log(
            f"Same-level non-blue box allowed despite weak blue candidate | "
            f"blue_status={blue_candidate['status']} | "
            f"blue_confidence={blue_candidate['confidence']:.2f} | "
            f"accept_threshold={blue_candidate['accept_threshold']:.2f} | "
            f"near_threshold={blue_candidate['near_threshold']:.2f}"
        )

    non_blue_detections = [d for d in detections if d.get("type") != "blue"]

    if not non_blue_detections:
        return False

    guard_reason = get_non_blue_box_open_guard_reason(clear_visible=clear_visible)

    if guard_reason is not None:
        write_log(
            f"Same-level non-blue box open skipped | "
            f"reason={guard_reason} | detections={len(non_blue_detections)}"
        )
        return False

    current_time = time.time()
    elapsed = current_time - last_non_blue_box_click_time

    if elapsed < NON_BLUE_BOX_CLICK_COOLDOWN_SECONDS:
        return False

    click_success = click_non_blue_box_once(GAME_HWND, non_blue_detections)
    last_non_blue_box_click_time = current_time

    if click_success:
        write_log(
            "Non-blue box opened during same-level flow; evaluating storage transfer policy."
        )
        try_move_backpack_to_storage_after_non_blue_box()
        write_log("Returning to same-level observation after non-blue box handling.")

    return click_success


def handle_chest_events(detections):
    """
    Convert raw detections into useful events.

    Behavior:
    - Blue chest: alert once when it first appears.
    - Brown chest: log once when it first appears.
    - No chest: reset after a short delay.
    """
    global last_seen_chest_time, last_state

    current_time = time.time()

    blue_detections = [d for d in detections if d["type"] == "blue"]
    brown_detections = [d for d in detections if d["type"] == "brown"]

    if blue_detections:
        best_blue = max(blue_detections, key=lambda d: d["confidence"])

        last_seen_chest_time = current_time

        if last_state != "blue":
            last_state = "blue"
            alert_blue_chest(best_blue)

        return "blue"

    if brown_detections:
        best_brown = max(brown_detections, key=lambda d: d["confidence"])

        last_seen_chest_time = current_time

        if last_state != "brown":
            last_state = "brown"
            log_brown_chest(best_brown)

        return "brown"

    # No detections
    if last_state != "none":
        if current_time - last_seen_chest_time >= NO_CHEST_RESET_SECONDS:
            write_log("Chest disappeared / reset.")
            last_state = "none"

    return "none"

def mouse_callback(event, x, y, flags, param):
    global mouse_x, mouse_y

    mouse_x = x
    mouse_y = y

    if event == cv2.EVENT_LBUTTONDOWN:
        safe_print(f"\nLeft click at: x={x}, y={y}")

    elif event == cv2.EVENT_RBUTTONDOWN:
        safe_print(f"\nRight click at: x={x}, y={y}")


def get_no_chest_policy_for_current_route():
    route = get_current_route()
    return get_no_chest_policy(
        route,
        DEFAULT_NO_CHEST_RETRIES,
        DEFAULT_MAX_TRIALS_IF_NO_CHEST,
    )


def get_max_trials_for_current_route():
    _, total_clears, _ = get_no_chest_policy_for_current_route()
    return total_clears


def reset_no_chest_trial_count(reason):
    state_memory.reset_no_chest_trial_count(reason, write_log=write_log)


def reset_route_detection_memory():
    state_memory.reset_route_detection_memory()


def get_blue_chest_accept_threshold():
    return EFFECTIVE_RECOGNITION_THRESHOLDS.get(
        "blue_chest_accept",
        MATCH_THRESHOLD,
    ) or MATCH_THRESHOLD


def classify_blue_chest_candidate(confidence):
    accept_threshold = get_blue_chest_accept_threshold()
    near_threshold = max(
        0.0,
        accept_threshold - ORPHAN_BLUE_CHEST_NEAR_THRESHOLD_MARGIN,
    )

    if confidence >= accept_threshold:
        status = "accepted"
    elif confidence >= near_threshold:
        status = "near_threshold"
    else:
        status = "weak"

    return {
        "status": status,
        "confidence": confidence,
        "accept_threshold": accept_threshold,
        "near_threshold": near_threshold,
        "margin": ORPHAN_BLUE_CHEST_NEAR_THRESHOLD_MARGIN,
    }


def orphan_blue_recovery_can_track():
    return (
        RECOVER_ORPHAN_BLUE_CHEST_BEFORE_BOSS
        and bot_state == STATE_LOOK_FOR_BOSS
        and not state_memory.blue_drop_handled_this_route
        and state_memory.post_clear_wait_started_at == 0
        and state_memory.reward_navigation_interruption is None
    )


def classify_best_blue_chest_candidate(detections):
    blue_confidence = max(
        (d.get("confidence", 0.0) for d in detections if d.get("type") == "blue"),
        default=0.0,
    )
    classification = classify_blue_chest_candidate(blue_confidence)
    classification["visible"] = blue_confidence > 0.0
    classification["orphan_recovery_tracking"] = (
        classification["status"] == "near_threshold"
        and orphan_blue_recovery_can_track()
    )
    classification["blocks_non_blue"] = (
        classification["status"] == "accepted"
        or classification["orphan_recovery_tracking"]
    )
    return classification


def stats_guard(func):
    """A stats line must never stop the bot."""
    @functools.wraps(func)
    def guarded(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            write_log(f"Stats skipped | {func.__name__} | {type(e).__name__}: {e}")
            return None

    return guarded


def stage_label(route):
    return f"{route['difficulty']} {route['level']}"


def route_chest_level(route):
    return get_chest_tier_for_route(route.get("difficulty"), route.get("chapter"), route.get("level"))


def chest_queue_count(screenshot, center):
    """
    How many chests wait in a bubble. In each row of squares the filled ones are darker than
    the empty ones; a row with no light square left is full. The bubble's own shade varies.
    """
    gray = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
    count = 0

    for dy in CHEST_QUEUE_ROWS:
        y = center[1] + dy
        row = [float(gray[y - 1:y + 2, center[0] + dx - 1:center[0] + dx + 2].mean()) for dx in CHEST_QUEUE_COLUMNS]
        lightest = max(row)
        count += len(row) if lightest < 130 else sum(value < lightest - 30 for value in row)

    return count


@stats_guard
def queued_chests(screenshot):
    """{kind of chest: how many are queued} from the bubbles on screen."""
    found = []

    for region_name in ("battle_top", "battle_bottom"):
        x1, y1, x2, y2 = REGIONS[region_name]
        band = screenshot[y1:y2, x1:x2]

        for kind, path in CHEST_BUBBLE_TEMPLATES.items():
            match = match_template(band, load_template(path))

            if match["confidence"] >= CHEST_BUBBLE_KIND_THRESHOLDS.get(kind, CHEST_BUBBLE_MATCH_THRESHOLD):
                found.append((match["confidence"], kind, (x1 + match["center"][0], y1 + match["center"][1])))

    # Bubbles share the same chest art, so one can match several templates: keep the strongest.
    queued = {}
    taken = []

    for _confidence, kind, center in sorted(found, key=lambda item: item[0], reverse=True):
        if all(abs(center[0] - x) >= 18 or abs(center[1] - y) >= 18 for x, y in taken):
            taken.append(center)
            queued[kind] = chest_queue_count(screenshot, center)

    return queued


def blue_budget_now(now):
    return min(BLUE_BUDGET_HOLDS, stats_budget + (now - stats_budget_at) / BLUE_BUDGET_REFILL_SECONDS)


@stats_guard
def stats_clear(result, seen_at, reason=None, queued=None):
    """One line per clear: blue, empty, or a chest that queued before this stage."""
    global stats_budget, stats_budget_at, stats_last_clear_at, stats_last_blue_at

    now = state_memory.post_clear_wait_started_at or seen_at
    route = get_current_route()
    budget = blue_budget_now(now)
    stage = stage_label(route)
    stats.write(
        "clear",
        stage=stage,
        chest_level=route_chest_level(route),
        result=result,
        reason=reason,
        clear_seconds=round(now - max(route_start_time, stats_last_clear_at), 1),
        first_on_visit=stats_last_clear_at < route_start_time,
        empty_clears_before=state_memory.no_chest_trial_count,
        since_last_blue=round(now - stats_last_blue_at, 1) if stats_last_blue_at else None,
        budget=round(budget, 2),
        right_after_chores=now - stats_chores_ended_at < 3,
        queued=queued,
    )
    stats.totals[f"{stage}: {result}"] += 1
    stats_last_clear_at = now
    stats_budget, stats_budget_at = budget, now

    if result in ("blue", "queued_earlier"):
        stats_budget = max(0.0, budget - 1)
        stats_last_blue_at = now


@stats_guard
def stats_common(queued):
    global stats_last_common_at

    now = time.time()
    route = get_current_route()
    stats.write(
        "common_opened",
        stage=stage_label(route),
        chest_level=route_chest_level(route),
        queued=queued,
        since_last_opening=round(now - stats_last_common_at, 1) if stats_last_common_at else None,
    )
    stats_last_common_at = now


@stats_guard
def stats_loot(context):
    """What the backpack's visible slots hold before a stash pass: the loot of what just opened."""
    screenshot = capture_window(GAME_HWND)
    grades = Counter(item_grade(screenshot, center) for center in backpack_grid_centers(screenshot))
    grades.pop(None, None)
    stats.write("loot", context=context, stage=stage_label(get_current_route()), items=sum(grades.values()), grades=dict(grades))


def stats_chore(event, seconds, **fields):
    """Something that kept the bot from watching the battle, like a stash pass or a boss run."""
    global stats_chores_ended_at, stats_chores_seconds

    stats_chores_ended_at = time.time()
    stats_chores_seconds += seconds
    stats.write(event, seconds=round(seconds, 1), **fields)


@stats_guard
def save_chest_tooltip_once(detections):
    """
    On the first blue chest of each stage in a run, keep a picture of the bubble's tooltip,
    which names the chest. It shows which chest level each stage really drops.
    """
    stage = stage_label(get_current_route())
    blue = [d for d in detections if d["type"] == "blue"]

    if stage in stats_tooltips_saved or not blue:
        return

    stats_tooltips_saved.add(stage)
    best = max(blue, key=lambda d: d["confidence"])
    _client_x, _client_y, screen_x, screen_y, _scaling = screenshot_local_to_click_coordinates(
        GAME_HWND,
        best["center_full"][0],
        best["center_full"][1],
        label="chest_tooltip",
    )

    if not input_controller.hover_screen_point(screen_x, screen_y, label="chest_tooltip"):
        return

    time.sleep(CHEST_TOOLTIP_WAIT_SECONDS)
    picture = stats.save_picture(f"chest-{stage}", capture_window(GAME_HWND))
    input_controller.rest_mouse(GAME_HWND, reason="chest_tooltip")
    stats.write("chest_tooltip", stage=stage, picture=picture)


@stats_guard
def stats_move(from_route, to_route, reason, ok):
    stats.write(
        "move",
        from_stage=stage_label(from_route) if from_route else None,
        to_stage=stage_label(to_route),
        reason=reason,
        seconds=round(time.time() - route_start_time, 1),
        ok=bool(ok),
    )


@stats_guard
def stats_run_start():
    left, top, right, bottom = win32gui.GetClientRect(GAME_HWND)
    stats.write(
        "run_start",
        version=APP_VERSION,
        build_time=build_time(),
        plan=[stage_label(route) for route in ROUTE],
        chest_levels=[route_chest_level(route) for route in ROUTE],
        window=[right - left, bottom - top],
        options={
            "rune_of_opening": HAS_RUNE_OF_OPENING,
            "boss_runs": USE_SOULSTONES_FOR_ACT_BOSSES,
            "use_all_soulstones": ACT_BOSS_USE_ALL_SOULSTONES,
            "boss_runs_per_chest": ACT_BOSS_MAX_ATTEMPTS,
            "cube": AUTO_SYNTHESIS_ENABLED,
            "stack_stash": STACK_STASH_AFTER_TRANSFER,
            "plaguelands": PLAGUELANDS_ENABLED,
            "plaguelands_difficulty": PLAGUELANDS_DIFFICULTY,
            "plaguelands_intensity": PLAGUELANDS_INTENSITY,
            "plaguelands_share": PLAGUELANDS_MIN_CONTAMINATION_SHARE,
            "shining_rift": SHINING_RIFT_ENABLED,
            "dungeons": DUNGEONS_ENABLED,
            "dungeon_difficulty": DUNGEON_DIFFICULTY,
            "dungeon_level": DUNGEON_LEVEL,
            "no_chest_retries": DEFAULT_NO_CHEST_RETRIES,
        },
    )


@stats_guard
def maybe_write_stats_summary(img, current_time):
    """Running totals every few minutes, plus which panels show and how fast the bot looks at the game."""
    global stats_frames, stats_summary_at, stats_chores_seconds

    stats_frames += 1
    elapsed = current_time - stats_summary_at

    if elapsed < STATS_SUMMARY_SECONDS:
        return

    watching = max(0.0, elapsed - stats_chores_seconds)
    stats.write(
        "summary",
        minutes=round(elapsed / 60, 1),
        chores_seconds=round(stats_chores_seconds, 1),
        looks_per_second=round(stats_frames / watching, 2) if watching else None,
        state=bot_state,
        stage=stage_label(get_current_route()),
        budget=round(blue_budget_now(current_time), 2),
        panels={
            "hidden": find_template_center(img, PANELS_HIDDEN_BUTTON_TEMPLATE_PATH, PANELS_HIDDEN_BUTTON_MATCH_THRESHOLD) is not None,
            "stash": stash_panel_is_open(img),
            "hero": find_template_center(img, HERO_TITLE_TEMPLATE_PATH, MOUSE_REST_MATCH_THRESHOLD) is not None,
            "portal": right_panel_center(img, "portal") is not None,
            "cube": right_panel_center(img, "cube") is not None,
        },
        totals=dict(stats.totals),
    )
    stats_frames = 0
    stats_chores_seconds = 0.0
    stats_summary_at = current_time


def handle_confirmed_blue_drop(detections, reason, details, allow_pre_boss=False):
    """
    Shared action once a blue drop is confirmed by normal or recovery logic.
    """
    global bot_state

    if not state_memory.boss_seen_this_route and not allow_pre_boss:
        write_log(
            f"Blue chest visible before boss warning without reward priority confirmation | "
            f"reason={reason} | {details}"
        )
        return {
            "state": bot_state,
            "boss_visible": False,
            "blue_chest_visible": True,
            "blue_log_visible": False,
            "message": "Blue chest visible; waiting for confirmation"
        }

    if not state_memory.boss_seen_this_route and allow_pre_boss:
        write_log(
            "Boss warning not detected, but confirmed blue reward appeared; "
            f"treating as missed boss-warning reward | "
            f"reason={reason} | {details}"
        )
        write_log("Confirmed orphan reward; opening before route advance.")
    elif state_memory.boss_seen_this_route:
        write_log(
            f"Confirmed post-boss blue reward; opening before route advance | "
            f"reason={reason} | {details}"
        )

    if state_memory.post_clear_wait_started_at > 0:
        write_log(
            f"Late blue reward detected after CLEAR; opening before route advance | "
            f"reason={reason} | {details}"
        )

    write_log(f"CONFIRMED BLUE DROP | reason={reason} | {details}")

    if ENABLE_BEEP:
        winsound.Beep(1600, 250)
        winsound.Beep(1900, 250)
        winsound.Beep(2200, 250)

    opens_chest = ENABLE_CLICKING or AUTO_OPEN_CONFIRMED_BLUE_CHEST
    confirmed_at = time.time()
    queued = None

    if opens_chest:
        write_log("Blue drop confirmed. Opening blue chest before route advance.")
        time.sleep(1.0)
        queued = queued_chests(capture_window(GAME_HWND))
        save_chest_tooltip_once(detections)

        click_success = click_blue_chest_once(GAME_HWND, detections)

        if not click_success:
            write_log(
                "Blue chest click failed; route will not advance. "
                "Pausing before any route transition."
            )
            bot_state = STATE_NAVIGATION_FAILED
            log_navigation_failed_marker("blue_chest_click_failed")
            return {
                "state": bot_state,
                "boss_visible": False,
                "blue_chest_visible": True,
                "blue_log_visible": False,
                "message": "Blue chest click failed; bot paused"
            }

        state_memory.blue_drop_handled_this_route = True
        write_log("Blue chest click completed.")
    else:
        state_memory.blue_drop_handled_this_route = True
        write_log("DRY RUN: would click blue chest once.")

    if STOP_IF_BLUE_CHEST_FOUND:
        reset_no_chest_trial_count("confirmed_blue_drop")

    # A one-stage plan stays put. A chest from before this stage doesn't count as this
    # stage's. A chest that didn't open stays queued and would read as a new chest on every
    # stage. In both cases the plan stays here too.
    chest_predates_stage = opens_chest and blue_chest_predates_stage()
    stats_clear("queued_earlier" if chest_predates_stage else "blue", confirmed_at, reason=reason, queued=queued)

    if len(ROUTE) == 1 or chest_predates_stage or (opens_chest and blue_chest_still_queued()):
        if opens_chest:
            stash_and_fight_after_blue_chest()

        write_log("Blue chest completed. Staying on the same stage.")
        repeat_current_route_after_blue_chest()
        return {
            "state": bot_state,
            "boss_visible": False,
            "blue_chest_visible": False,
            "blue_log_visible": False,
            "message": "Repeated same route after blue chest"
        }

    # The game keeps farming during the stash pass, so press the next stage first: the
    # pass then costs no farming time.
    advance_route(do_navigation=True, reason="blue_drop_confirmed")

    if opens_chest and bot_state != STATE_NAVIGATION_FAILED:
        stash_and_fight_after_blue_chest()

    return {
        "state": bot_state,
        "boss_visible": False,
        "blue_chest_visible": False,
        "blue_log_visible": False,
        "message": "Advanced route; freeze started"
    }


def retry_detector_cycle_current_route():
    """
    Retry detection on the currently selected level without map navigation.
    """
    global bot_state
    global freeze_start_time

    route = get_current_route()

    log_detector_retry_marker("no_chest_below_limit")
    reset_route_detection_memory()

    bot_state = STATE_FREEZE_AFTER_SWITCH
    freeze_start_time = time.time()

    write_log(
        f"No-chest below limit; retrying detector cycle on same selected level | "
        f"route={route['name']} | {route['difficulty']} | {route['chapter']} | "
        f"{route['level']} | no_chest_clears={state_memory.no_chest_trial_count}/{get_max_trials_for_current_route()}"
    )
    write_log("No route navigation will be performed for this retry.")
    write_log("Detector cycle reset. Entering freeze window before looking for boss warning.")


def handle_clear_no_chest_trial(clear_conf):
    """
    Handle CLEAR as a fallback signal that the level ended without blue chest.
    """

    if state_memory.clear_handled_this_trial:
        return {
            "state": bot_state,
            "boss_visible": False,
            "blue_chest_visible": False,
            "blue_log_visible": False,
            "message": "CLEAR already handled for this trial"
        }

    state_memory.clear_handled_this_trial = True
    stats_clear("empty", time.time())
    state_memory.no_chest_trial_count += 1

    no_chest_retries, max_trials, policy_source = get_no_chest_policy_for_current_route()
    route = get_current_route()

    write_log(
        f"CLEAR detected | confidence={clear_conf:.2f} | "
        f"route={route['name']} | no blue drop confirmed"
    )
    write_log(
        f"No-chest trial counted | "
        f"count={state_memory.no_chest_trial_count}/{max_trials} | "
        f"no_chest_retries={no_chest_retries} | "
        f"total_allowed_no_chest_clears={max_trials} | "
        f"source={policy_source} | route={route['level']}"
    )

    if state_memory.no_chest_trial_count < max_trials:
        write_log(
            f"No-chest trial below limit. Retrying detector cycle on same selected level | "
            f"count={state_memory.no_chest_trial_count}/{max_trials} | "
            f"retries_allowed={no_chest_retries}"
        )
        retry_detector_cycle_current_route()

        return {
            "state": bot_state,
            "boss_visible": False,
            "blue_chest_visible": False,
            "blue_log_visible": False,
            "message": "No-chest CLEAR counted; retrying detector cycle"
        }

    write_log(
        f"Max no-chest trials reached | "
        f"count={state_memory.no_chest_trial_count}/{max_trials} | "
        f"no_chest_retries={no_chest_retries} | route={route['level']}"
    )

    if ASSUME_MAILBOX_AFTER_MAX_TRIALS:
        write_log("Mailbox fallback assumed after max no-chest trials. Mailbox will not be opened.")

    reset_no_chest_trial_count("max_no_chest_trials_reached")
    write_log("Advancing to next level after max no-chest trials.")
    advance_route(do_navigation=True, reason="max_no_chest_trials_reached")

    return {
        "state": bot_state,
        "boss_visible": False,
        "blue_chest_visible": False,
        "blue_log_visible": False,
        "message": "Max no-chest trials reached; advanced route"
    }


def handle_bot_state(
    img,
    detections,
    boss_visible,
    boss_region,
    boss_pixels,
    boss_conf,
    clear_visible=False,
    clear_conf=0.0,
):
    """
    Gated bot state machine.

    State 1: FREEZE_AFTER_SWITCH
        Ignore all trigger actions for safety.

    State 2: LOOK_FOR_BOSS
        Only boss warning can advance the state.

    State 3: LOOK_FOR_BLUE_DROP
        Boss detector is ignored.
        Blue chest + blue log are remembered inside a safe post-boss window.
    """
    global bot_state
    global freeze_start_time

    current_time = time.time()
    blue_detections = [d for d in detections if d["type"] == "blue"]
    blue_chest_visible = bool(blue_detections)
    best_blue_confidence = (
        max((d["confidence"] for d in blue_detections), default=0.0)
    )
    blue_log_visible, blue_log_region, blue_log_pixels = detect_blue_log(img)

    if (
        blue_chest_visible
        and blue_log_visible
        and not state_memory.blue_drop_handled_this_route
        and bot_state != STATE_FREEZE_AFTER_SWITCH
    ):
        if state_memory.post_clear_wait_started_at > 0:
            priority_reason = "late_blue_reward_after_clear"
        elif not state_memory.boss_seen_this_route:
            priority_reason = "orphan_blue_chest_and_log"
        else:
            priority_reason = "reward_priority_before_state_transition"

        write_log(
            f"Reward priority triggered before route advance | "
            f"state={bot_state} | reason={priority_reason} | "
            f"blue_confidence={best_blue_confidence:.2f} | "
            f"log_region={blue_log_region} | blue_pixels={blue_log_pixels}"
        )

        return handle_confirmed_blue_drop(
            detections,
            priority_reason,
            f"blue_confidence={best_blue_confidence:.2f} | "
            f"log_region={blue_log_region} | blue_pixels={blue_log_pixels}",
            allow_pre_boss=True
        )

    # State 1: Freeze after switching route
    if bot_state == STATE_FREEZE_AFTER_SWITCH:
        freeze_elapsed = current_time - freeze_start_time
        freeze_remaining = FREEZE_SECONDS_AFTER_SWITCH - freeze_elapsed

        if freeze_remaining <= 0:
            bot_state = STATE_LOOK_FOR_BOSS
            write_log("Freeze ended. Now looking for boss warning.")

            return {
                "state": bot_state,
                "boss_visible": False,
                "blue_chest_visible": False,
                "blue_log_visible": False,
                "message": "Looking for boss warning"
            }

    # State 2: Look for boss only
    if bot_state == STATE_LOOK_FOR_BOSS:
        if blue_chest_visible:
            blue_candidate = classify_blue_chest_candidate(best_blue_confidence)
            recoverable_blue = blue_candidate["status"] in {"accepted", "near_threshold"}

            if state_memory.orphan_blue_chest_first_seen == 0:
                state_memory.orphan_blue_chest_first_seen = current_time
                write_log(
                    f"Orphan blue chest detected before boss confirmation | "
                    f"blue_status={blue_candidate['status']} | "
                    f"blue_confidence={best_blue_confidence:.2f} | "
                    f"accept_threshold={blue_candidate['accept_threshold']:.2f} | "
                    f"near_threshold={blue_candidate['near_threshold']:.2f} | "
                    f"required_cycles={ORPHAN_BLUE_CHEST_CONFIRM_CYCLES}"
                )

            if recoverable_blue:
                state_memory.orphan_blue_chest_confirm_count += 1
            else:
                if state_memory.orphan_blue_chest_confirm_count > 0:
                    write_log(
                        f"Orphan blue recovery counter reset by weak blue candidate | "
                        f"previous_cycles={state_memory.orphan_blue_chest_confirm_count} | "
                        f"blue_confidence={best_blue_confidence:.2f} | "
                        f"near_threshold={blue_candidate['near_threshold']:.2f}"
                    )
                state_memory.orphan_blue_chest_confirm_count = 0

            orphan_blue_elapsed = current_time - state_memory.orphan_blue_chest_first_seen
            orphan_blue_ready = (
                orphan_blue_recovery_can_track()
                and recoverable_blue
                and state_memory.orphan_blue_chest_confirm_count >= ORPHAN_BLUE_CHEST_CONFIRM_CYCLES
            )

            if orphan_blue_ready:
                recovery_kind = (
                    "accepted"
                    if blue_candidate["status"] == "accepted"
                    else "near_threshold"
                )
                write_log(
                    f"Orphan blue recovery confirmed | kind={recovery_kind} | "
                    f"cycles={state_memory.orphan_blue_chest_confirm_count}/"
                    f"{ORPHAN_BLUE_CHEST_CONFIRM_CYCLES} | "
                    f"visible_seconds={orphan_blue_elapsed:.2f} | "
                    f"blue_confidence={best_blue_confidence:.2f} | "
                    f"accept_threshold={blue_candidate['accept_threshold']:.2f} | "
                    f"near_threshold={blue_candidate['near_threshold']:.2f}"
                )
                write_log(
                    "Clicking orphan blue chest and continuing normal blue "
                    "reward/storage/repeat/advance flow."
                )

                return handle_confirmed_blue_drop(
                    detections,
                    f"orphan_blue_chest_{recovery_kind}_stable_before_boss",
                    f"cycles={state_memory.orphan_blue_chest_confirm_count}/"
                    f"{ORPHAN_BLUE_CHEST_CONFIRM_CYCLES} | "
                    f"visible_seconds={orphan_blue_elapsed:.2f} | "
                    f"blue_confidence={best_blue_confidence:.2f} | "
                    f"accept_threshold={blue_candidate['accept_threshold']:.2f} | "
                    f"near_threshold={blue_candidate['near_threshold']:.2f}",
                    allow_pre_boss=True,
                )

            if not RECOVER_ORPHAN_BLUE_CHEST_BEFORE_BOSS:
                write_log(
                    f"Orphan blue recovery disabled; waiting for boss/log confirmation | "
                    f"blue_confidence={best_blue_confidence:.2f}"
                )
            elif not recoverable_blue:
                write_log(
                    f"Orphan blue recovery ignoring weak candidate | "
                    f"blue_status={blue_candidate['status']} | "
                    f"blue_confidence={best_blue_confidence:.2f} | "
                    f"accept_threshold={blue_candidate['accept_threshold']:.2f} | "
                    f"near_threshold={blue_candidate['near_threshold']:.2f}"
                )
            elif state_memory.orphan_blue_chest_confirm_count < ORPHAN_BLUE_CHEST_CONFIRM_CYCLES:
                write_log(
                    f"Orphan blue recovery waiting for stability | "
                    f"blue_status={blue_candidate['status']} | "
                    f"cycles={state_memory.orphan_blue_chest_confirm_count}/"
                    f"{ORPHAN_BLUE_CHEST_CONFIRM_CYCLES} | "
                    f"blue_confidence={best_blue_confidence:.2f} | "
                    f"accept_threshold={blue_candidate['accept_threshold']:.2f} | "
                    f"near_threshold={blue_candidate['near_threshold']:.2f}"
                )
        else:
            if state_memory.orphan_blue_chest_confirm_count > 0:
                write_log(
                    f"Orphan blue chest no longer visible; recovery counter reset | "
                    f"previous_cycles={state_memory.orphan_blue_chest_confirm_count}"
                )

            state_memory.orphan_blue_chest_first_seen = 0
            state_memory.orphan_blue_chest_confirm_count = 0

        if boss_visible:
            state_memory.boss_seen_this_route = True
            bot_state = STATE_LOOK_FOR_BLUE_DROP
            state_memory.orphan_blue_chest_first_seen = 0
            state_memory.orphan_blue_chest_confirm_count = 0

            # Clear blue memory when boss is first confirmed.
            state_memory.last_blue_log_seen_after_boss = 0
            state_memory.last_blue_chest_seen_after_boss = 0

            write_log(
                f"Boss warning confirmed | "
                f"region={boss_region} | "
                f"red_pixels={boss_pixels} | "
                f"confidence={boss_conf:.2f}. "
                f"Blue-drop detector armed."
            )

            return {
                "state": bot_state,
                "boss_visible": True,
                "blue_chest_visible": False,
                "blue_log_visible": False,
                "message": "Boss confirmed; blue-drop detector armed"
            }

        return {
            "state": bot_state,
            "boss_visible": boss_visible,
            "blue_chest_visible": blue_chest_visible,
            "blue_log_visible": blue_log_visible,
            "message": (
                "Looking for boss warning"
                if not blue_chest_visible
                else "Orphan blue chest visible; waiting for confirmation"
            )
        }

    # State 3: Look for blue drop only
    if bot_state == STATE_LOOK_FOR_BLUE_DROP:
        if blue_chest_visible:
            state_memory.last_blue_chest_seen_after_boss = current_time

        if blue_log_visible:
            state_memory.last_blue_log_seen_after_boss = current_time

        blue_chest_recent = blue_signal_recent(
            state_memory.last_blue_chest_seen_after_boss,
            current_time,
            POST_BOSS_DROP_WINDOW_SECONDS,
        )

        blue_log_recent = blue_signal_recent(
            state_memory.last_blue_log_seen_after_boss,
            current_time,
            POST_BOSS_DROP_WINDOW_SECONDS,
        )

        if (
            state_memory.boss_seen_this_route
            and blue_chest_recent
            and blue_log_recent
            and not state_memory.blue_drop_handled_this_route
        ):
            return handle_confirmed_blue_drop(
                detections,
                "post_boss_blue_chest_and_log",
                f"blue_chest_recent={blue_chest_recent} | "
                f"blue_log_recent={blue_log_recent} | "
                f"log_region={blue_log_region} | "
                f"blue_pixels={blue_log_pixels}"
            )

        if clear_visible:
            state_memory.last_clear_seen_time = current_time
            state_memory.post_clear_best_conf = max(state_memory.post_clear_best_conf, clear_conf)

            if state_memory.blue_drop_handled_this_route:
                if not state_memory.clear_handled_this_trial:
                    state_memory.clear_handled_this_trial = True
                    write_log(
                        f"CLEAR ignored because blue drop was already handled | "
                        f"confidence={clear_conf:.2f}"
                    )
            else:
                if state_memory.post_clear_wait_started_at == 0:
                    state_memory.post_clear_wait_started_at = current_time
                    state_memory.post_clear_best_conf = clear_conf
                    write_log(
                        f"CLEAR detected; waiting for late blue reward | "
                        f"confidence={clear_conf:.2f} | "
                        f"wait_seconds={POST_CLEAR_REWARD_WAIT_SECONDS:.1f}"
                    )

        if state_memory.post_clear_wait_started_at > 0 and not state_memory.blue_drop_handled_this_route:
            post_clear_elapsed = current_time - state_memory.post_clear_wait_started_at

            if post_clear_elapsed >= POST_CLEAR_REWARD_WAIT_SECONDS:
                return handle_clear_no_chest_trial(state_memory.post_clear_best_conf)

        return {
            "state": bot_state,
            "boss_visible": False,
            "blue_chest_visible": blue_chest_visible,
            "blue_log_visible": blue_log_visible,
            "message": (
                f"Looking for blue drop | "
                f"chest_recent={blue_chest_recent} | "
                f"log_recent={blue_log_recent} | "
                f"post_clear_wait={state_memory.post_clear_wait_started_at > 0}"
            )
        }

    return {
        "state": bot_state,
        "boss_visible": False,
        "blue_chest_visible": False,
        "blue_log_visible": False,
        "message": "Unknown state"
    }


def get_stash_tab_templates(selected=False):
    templates = STASH_TAB_SELECTED_TEMPLATES if selected else STASH_TAB_TEMPLATES

    if not isinstance(templates, dict):
        return {}

    return {
        stash_name: path
        for stash_name, path in templates.items()
        if stash_name in STASH_PAGE_ORDER and path
    }


def get_storage_stash_search_region():
    return REGIONS.get(STORAGE_STASH_SEARCH_REGION, REGIONS.get("hero_panel", (0, 220, 640, 680)))


def next_stash_page_name(current_stash):
    if current_stash not in STASH_PAGE_ORDER:
        return None

    index = STASH_PAGE_ORDER.index(current_stash)
    return STASH_PAGE_ORDER[(index + 1) % len(STASH_PAGE_ORDER)]


def detect_storage_stash_page(screenshot):
    # Every tab is always visible, so only the selected-tab look tells which page is open.
    templates = get_stash_tab_templates(selected=True) or get_stash_tab_templates()

    if not templates:
        return {
            "detected": False,
            "stash": None,
            "confidence": 0.0,
            "reason": "stash_tab_templates_missing_or_invalid",
        }

    return detect_current_stash_page(
        screenshot,
        templates,
        get_storage_stash_search_region(),
        STASH_TAB_MATCH_THRESHOLD,
    )


def check_current_stash_grid_space(screenshot):
    return check_stash_grid_space(
        screenshot,
        STASH_BLANK_TEMPLATE,
        STASH_SORT_TEMPLATE,
        get_storage_stash_search_region(),
        STORAGE_ANCHOR_MATCH_THRESHOLD,
        STASH_LAST_SLOT_BLANK_THRESHOLD,
        STASH_LAST_SLOT_UNCERTAIN_MARGIN,
        STORAGE_GRID_ANCHOR_OFFSET_X,
        STORAGE_GRID_ANCHOR_OFFSET_Y,
        STORAGE_GRID_SLOT_WIDTH,
        STORAGE_GRID_SLOT_HEIGHT,
        STORAGE_GRID_SLOT_GAP_X,
        STORAGE_GRID_SLOT_GAP_Y,
        STORAGE_GRID_ROWS,
        STORAGE_GRID_COLS,
        save_debug=SAVE_DEBUG_SCREENSHOTS,
        force_debug_on_failure=ALWAYS_SAVE_STORAGE_DIAGNOSTICS_ON_FAILURE,
    )


def find_stash_sort_button(screenshot):
    try:
        found, center, confidence, match_info = find_template_in_box(
            screenshot,
            STASH_SORT_TEMPLATE,
            get_storage_stash_search_region(),
            STORAGE_ANCHOR_MATCH_THRESHOLD,
            label="stash_sort",
        )
    except Exception as e:
        write_log(
            f"Stash sort button detection failed | "
            f"template={STASH_SORT_TEMPLATE} | error={e}"
        )
        return {
            "found": False,
            "center": None,
            "confidence": 0.0,
            "match_info": None,
            "error": str(e),
        }

    return {
        "found": found,
        "center": center,
        "confidence": confidence,
        "match_info": match_info,
        "error": None,
    }


def sort_current_stash_before_full_check(hwnd, screenshot, stash_label, attempt, max_pages):
    if not SORT_STASH_BEFORE_FULL_CHECK:
        write_log(
            f"Stash sort skipped before full check: disabled by config | "
            f"stash={stash_label} | attempt={attempt}/{max_pages}"
        )
        return screenshot

    sort_button = find_stash_sort_button(screenshot)
    write_log(
        f"Stash sort button search | stash={stash_label} | attempt={attempt}/{max_pages} | "
        f"found={sort_button.get('found')} | "
        f"confidence={sort_button.get('confidence', 0.0):.2f} | "
        f"threshold={STORAGE_ANCHOR_MATCH_THRESHOLD:.2f} | "
        f"center={sort_button.get('center')}"
    )

    if not sort_button.get("found") or sort_button.get("center") is None:
        write_log(
            f"Storage transfer aborted safely: stash sort button not found | "
            f"stash={stash_label} | attempt={attempt}/{max_pages} | "
            f"confidence={sort_button.get('confidence', 0.0):.2f}"
        )
        return None

    center_x, center_y = sort_button["center"]
    click_ok = click_window_point(
        hwnd,
        center_x,
        center_y,
        label="stash_sort",
    )

    if not click_ok:
        write_log(
            f"Storage transfer aborted safely: stash sort click failed | "
            f"stash={stash_label} | center={sort_button.get('center')}"
        )
        return None

    write_log(
        f"Stash sort click sent before full check | "
        f"stash={stash_label} | center={sort_button.get('center')} | "
        f"wait={POST_STASH_SORT_WAIT_SECONDS:.2f}s"
    )
    time.sleep(POST_STASH_SORT_WAIT_SECONDS)

    try:
        return capture_window(hwnd)
    except Exception as e:
        write_log(
            f"Storage transfer aborted safely: screenshot after stash sort failed | "
            f"stash={stash_label} | error={e}"
        )
        return None


def click_stash_page_tab(hwnd, screenshot, stash_name):
    # Tabs differ only by their number, so one look can score high on a neighbouring
    # tab; trying both looks and keeping the best score lands on the right one.
    template_paths = [
        path
        for path in (
            get_stash_tab_templates().get(stash_name),
            get_stash_tab_templates(selected=True).get(stash_name),
        )
        if path
    ]

    if not template_paths:
        write_log(f"Stash switch failed: template missing from config | stash={stash_name}")
        return False

    found, center, confidence, template_path = False, None, 0.0, None

    for path in template_paths:
        try:
            path_found, path_center, path_confidence, _match_info = find_template_in_box(
                screenshot,
                path,
                get_storage_stash_search_region(),
                STASH_TAB_MATCH_THRESHOLD,
                label=f"select_{stash_name}",
            )
        except Exception as e:
            write_log(
                f"Stash switch failed: target tab detection error | "
                f"target={stash_name} | path={path} | error={e}"
            )
            return False

        if path_confidence > confidence:
            found, center, confidence, template_path = (
                path_found,
                path_center,
                path_confidence,
                path,
            )

    write_log(
        f"Stash tab search | target={stash_name} | "
        f"confidence={confidence:.2f} | threshold={STASH_TAB_MATCH_THRESHOLD:.2f} | "
        f"center={center} | template={template_path}"
    )

    if not found or center is None:
        write_log(
            f"Stash switch failed: target tab not found | "
            f"target={stash_name} | confidence={confidence:.2f}"
        )
        return False

    if stash_tab_is_selected(screenshot, stash_name, center):
        write_log(f"Stash tab already open | target={stash_name} | center={center}")
        return True

    # Wait for the tab to show its selected look rather than a fixed pause. The first click
    # on an inactive game window may only activate it, hence one more try.
    for attempt in (1, 2):
        click_ok = click_window_point(
            hwnd,
            center[0],
            center[1],
            label=f"stash_tab_{stash_name}",
            settle_seconds=0,
        )

        if not click_ok:
            write_log(
                f"Stash switch failed safely during click | "
                f"target={stash_name} | center={center}"
            )
            return False

        shown, _screenshot = wait_for_screen(
            lambda s: stash_tab_is_selected(s, stash_name, center),
            max(2 * STASH_SWITCH_WAIT_SECONDS, 0.5),
        )

        if shown:
            write_log(f"Stash switch click sent | target={stash_name} | center={center} | attempt={attempt}")
            return True

    write_log(f"Stash switch failed: the tab didn't open | target={stash_name} | center={center}")
    return False


def stash_tab_is_selected(screenshot, stash_name, center):
    """True when the tab at center shows its selected look (only the open tab does)."""
    path = get_stash_tab_templates(selected=True).get(stash_name)

    try:
        template = load_template(path) if path else None
    except FileNotFoundError:
        template = None

    if template is None:
        return False

    height, width = template.shape[:2]
    x, y = center
    box = crop(screenshot, (x - width // 2 - 6, y - height // 2 - 6, x + width // 2 + 6, y + height // 2 + 6))

    if box is None or box.shape[0] < height or box.shape[1] < width:
        return False

    return match_template(box, template)["confidence"] >= STASH_TAB_SELECTED_THRESHOLD


def ensure_storage_stash_has_space(hwnd, screenshot):
    if not AUTO_SWITCH_STASH_WHEN_FULL:
        write_log("Auto stash switch disabled; continuing storage transfer without stash scan.")
        return screenshot

    max_pages = max(1, min(MAX_STASH_PAGES_TO_SCAN, len(STASH_PAGE_ORDER)))
    current_screenshot = screenshot
    checked_pages = []
    expected_current_page = None

    for attempt in range(1, max_pages + 1):
        try:
            stash_page = detect_storage_stash_page(current_screenshot)
            visual_stash_name = stash_page.get("stash")
            visual_detected = stash_page.get("detected")
            stash_name = (
                expected_current_page
                if expected_current_page in STASH_PAGE_ORDER
                else visual_stash_name
            )
            stash_label = stash_name or "unknown"

            if expected_current_page is not None and visual_stash_name != expected_current_page:
                write_log(
                    f"Stash page visual/expected mismatch before sort | "
                    f"attempt={attempt}/{max_pages} | visual={visual_stash_name} | "
                    f"visual_detected={visual_detected} | expected={expected_current_page} | "
                    f"using={stash_label}"
                )

            current_screenshot = sort_current_stash_before_full_check(
                hwnd,
                current_screenshot,
                stash_label,
                attempt,
                max_pages,
            )

            if current_screenshot is None:
                return None

            stash_page = detect_storage_stash_page(current_screenshot)
            visual_stash_name = stash_page.get("stash")
            visual_detected = stash_page.get("detected")
            stash_name = (
                expected_current_page
                if expected_current_page in STASH_PAGE_ORDER
                else visual_stash_name
            )
            stash_label = stash_name or "unknown"

            if expected_current_page is not None and visual_stash_name != expected_current_page:
                write_log(
                    f"Stash page visual/expected mismatch after sort | "
                    f"attempt={attempt}/{max_pages} | visual={visual_stash_name} | "
                    f"visual_detected={visual_detected} | expected={expected_current_page} | "
                    f"using={stash_label}"
                )

            grid_space = check_current_stash_grid_space(current_screenshot)
        except Exception as e:
            write_log(
                f"Storage transfer aborted safely: stash visual check failed | "
                f"attempt={attempt}/{max_pages} | error={e}"
            )
            return None

        if stash_label in checked_pages:
            write_log(
                f"Storage scan revisiting stash label | stash={stash_label} | "
                f"attempt={attempt}/{max_pages} | checked={checked_pages} | "
                f"expected_current_page={expected_current_page}"
            )

        checked_pages.append(stash_label)

        anchor = grid_space.get("anchor", {})
        write_log(
            f"Stash grid space check | attempt={attempt}/{max_pages} | "
            f"stash={stash_label} | visual_stash={visual_stash_name} | "
            f"expected_stash={expected_current_page} | "
            f"stash_confidence={stash_page.get('confidence', 0.0):.2f} | "
            f"anchor_found={anchor.get('found')} | anchor_confidence={anchor.get('confidence', 0.0):.2f} | "
            f"anchor_label={anchor.get('label')} | "
            f"grid_first_slot_center={grid_space.get('grid_first_slot_center')} | "
            f"blank_count={grid_space.get('blank_count')} | "
            f"occupied_count={grid_space.get('occupied_count')} | "
            f"uncertain_count={grid_space.get('uncertain_count')} | "
            f"best_blank_confidence={grid_space.get('best_blank_confidence', 0.0):.2f} | "
            f"blank_threshold={STASH_LAST_SLOT_BLANK_THRESHOLD:.2f} | "
            f"status={grid_space.get('status')} | reason={grid_space.get('reason')} | "
            f"debug_grid_annotated={grid_space.get('debug_grid_annotated_path')}"
        )

        if grid_space.get("status") == "available":
            write_log(
                f"Stash page has available grid slot; continuing storage transfer | "
                f"stash={stash_label} | checked={checked_pages} | "
                f"blank_count={grid_space.get('blank_count')} | "
                f"best_blank_confidence={grid_space.get('best_blank_confidence', 0.0):.2f}"
            )
            return current_screenshot

        if grid_space.get("status") == "uncertain":
            write_log(
                f"Storage transfer aborted safely: stash grid space state uncertain | "
                f"stash={stash_label} | checked={checked_pages} | "
                f"reason={grid_space.get('reason')} | "
                f"blank_count={grid_space.get('blank_count')} | "
                f"occupied_count={grid_space.get('occupied_count')} | "
                f"uncertain_count={grid_space.get('uncertain_count')} | "
                f"debug_grid_annotated={grid_space.get('debug_grid_annotated_path')}"
            )
            return None

        if not stash_page.get("detected") or stash_name not in STASH_PAGE_ORDER:
            write_log(
                f"Storage transfer aborted safely: current stash page unknown while grid appears full | "
                f"stash_confidence={stash_page.get('confidence', 0.0):.2f} | "
                f"checked={checked_pages}"
            )
            return None

        if attempt >= max_pages:
            break

        next_stash = next_stash_page_name(stash_name)

        if next_stash is None:
            write_log(
                f"Storage transfer aborted safely: could not determine next stash page | "
                f"current={stash_name} | checked={checked_pages}"
            )
            return None

        write_log(
            f"Current stash grid appears full; switching stash page | "
            f"current={stash_name} | next={next_stash} | attempt={attempt}/{max_pages}"
        )

        if not click_stash_page_tab(hwnd, current_screenshot, next_stash):
            write_log(
                f"Storage transfer aborted safely: stash switch failed | "
                f"current={stash_name} | next={next_stash} | checked={checked_pages}"
            )
            return None

        expected_current_page = next_stash
        write_log(
            f"Stash switch target recorded | target={next_stash} | "
            f"checked={checked_pages}"
        )

        try:
            current_screenshot = capture_window(hwnd)
        except Exception as e:
            write_log(
                f"Storage transfer aborted safely: screenshot after stash switch failed | "
                f"next={next_stash} | error={e}"
            )
            return None

    write_log(
        f"Storage transfer aborted safely: all checked stash pages appear full | "
        f"checked={checked_pages} | max_pages={max_pages}"
    )
    return None


def get_stash_stack_pages():
    if not isinstance(STASH_STACK_PAGES, (list, tuple)):
        return []

    return [stash_name for stash_name in STASH_STACK_PAGES if stash_name in STASH_PAGE_ORDER]


def load_backpack_to_storage_template(context):
    try:
        template = load_template(BACKPACK_TO_STORAGE_TEMPLATE_PATH)
    except FileNotFoundError as e:
        write_log(
            f"Storage transfer skipped: template missing | context={context} | "
            f"path={BACKPACK_TO_STORAGE_TEMPLATE_PATH} | error={e}"
        )
        return None

    if template is None:
        write_log(
            f"Storage transfer skipped: template failed to load | "
            f"context={context} | path={BACKPACK_TO_STORAGE_TEMPLATE_PATH}"
        )

    return template


def backpack_holds_items():
    """
    True when the backpack holds an item. Stash All leaves gaps it never closes, so a top
    that looks empty is sorted (which packs items at the top) and looked at again.
    A backpack that can't be seen at all (its HERO title covered or gone) counts as holding
    items: Stash All on an empty backpack does nothing, but skipping it lets loot pile up.
    """
    scroll_backpack_to_top()
    screenshot = capture_window(GAME_HWND)

    if not backpack_grid_centers(screenshot):
        write_log("Backpack not visible (HERO title not found); pressing Stash All anyway")
        return True

    if count_items(screenshot, backpack_grid_centers) > 0:
        return True

    sort_backpack()
    return count_items(capture_window(GAME_HWND), backpack_grid_centers) > 0


def run_stash_stack_pass(template, context, press_stash_all=True):
    """
    Press stash all on each configured stash tab in order (1 -> 2 -> 3 -> 4), so every
    backpack item first stacks onto a matching item on an earlier tab before it
    takes a new slot. Around blue chests and act boss fights it also notes which
    soulstone difficulties each tab and the backpack hold.

    Once the backpack is empty the remaining tabs are skipped (unless soulstones are
    being looked for). Returns False when a tab couldn't be opened or read.
    """
    pages = get_stash_stack_pages()
    scan_soulstones = USE_SOULSTONES_FOR_ACT_BOSSES and context.startswith(("blue_chest", "act_boss"))
    found_soulstones = set()

    if not pages:
        write_log(
            f"Stash stack pass skipped: no valid stash_stack_pages configured | "
            f"context={context} | configured={STASH_STACK_PAGES}"
        )
        return False

    write_log(f"Stash stack pass started | context={context} | pages={pages}")
    pass_started = time.time()
    tab_items = {}
    stacked_pages = []
    completed = True
    backpack_has_items = press_stash_all and backpack_holds_items()

    if press_stash_all and not backpack_has_items:
        write_log(f"Stash stack pass: the backpack is empty; no Stash All needed | context={context}")

    # Soulstones only reach a stash tab through Stash All, so after the first full scan only
    # the tabs that just got items, or held soulstones last time, are looked at again.
    full_scan = soulstone_scan_time == 0
    soulstone_tabs = {location for slots in soulstone_slots.values() for location, _slot in slots}

    for stash_name in pages:
        stash_here = backpack_has_items
        scan_here = scan_soulstones and (full_scan or stash_here or stash_name in soulstone_tabs)

        if not stash_here and not scan_here:
            continue

        try:
            screenshot = capture_window(GAME_HWND)
        except Exception as e:
            write_log(
                f"Stash stack pass aborted: screenshot failed | "
                f"stash={stash_name} | context={context} | error={e}"
            )
            completed = False
            break

        if screenshot is None:
            write_log(
                f"Stash stack pass aborted: screenshot failed | "
                f"stash={stash_name} | context={context}"
            )
            completed = False
            break

        if not click_stash_page_tab(GAME_HWND, screenshot, stash_name):
            write_log(
                f"Stash stack pass skipped tab: switch failed | "
                f"stash={stash_name} | context={context}"
            )
            completed = False
            continue

        try:
            screenshot = capture_window(GAME_HWND)
        except Exception as e:
            write_log(
                f"Stash stack pass aborted: screenshot after tab switch failed | "
                f"stash={stash_name} | context={context} | error={e}"
            )
            completed = False
            break

        if screenshot is None:
            write_log(
                f"Stash stack pass aborted: screenshot after tab switch failed | "
                f"stash={stash_name} | context={context}"
            )
            completed = False
            break

        if stash_here:
            if click_backpack_to_storage_button(screenshot, template, f"{context}:stack_{stash_name}"):
                stacked_pages.append(stash_name)
            else:
                completed = False

            # Stash All stops short of a full tab only when it has nothing left to move.
            tab_items[stash_name] = count_items(capture_window(GAME_HWND), stash_grid_centers)
            tab_full = tab_items[stash_name] >= STORAGE_GRID_ROWS * STORAGE_GRID_COLS
            backpack_has_items = tab_full and backpack_holds_items()

        if scan_here:
            found_soulstones |= scan_open_stash_tab_for_soulstones(stash_name, context)

    if backpack_has_items:
        # Every tab is full: pack what is left at the top for the full-inventory check.
        sort_backpack()

    write_log(
        f"Stash stack pass finished | context={context} | "
        f"stacked={stacked_pages} | requested={pages} | items_left_in_backpack={backpack_has_items} | "
        f"tab_items={tab_items}"
    )
    stats_chore(
        "stash",
        time.time() - pass_started,
        context=context,
        tabs_pressed=len(stacked_pages),
        tab_items=tab_items,
        items_left=backpack_has_items,
        completed=completed,
    )

    if scan_soulstones:
        found_soulstones |= scan_backpack_for_soulstones(context)
        record_soulstone_scan(found_soulstones, context)

    return completed


def item_grid_centers(first_center, rows, cols):
    pitch_x = STORAGE_GRID_SLOT_WIDTH + STORAGE_GRID_SLOT_GAP_X
    pitch_y = STORAGE_GRID_SLOT_HEIGHT + STORAGE_GRID_SLOT_GAP_Y
    return [
        (first_center[0] + col * pitch_x, first_center[1] + row * pitch_y)
        for row in range(rows)
        for col in range(cols)
    ]


def stash_grid_centers(screenshot):
    """Slot centers of the open stash tab (7x7, anchored on the sort button)."""
    sort_button = find_stash_sort_button(screenshot)

    if not sort_button.get("found") or sort_button.get("center") is None:
        return []

    first_center = (
        sort_button["center"][0] + STORAGE_GRID_ANCHOR_OFFSET_X,
        sort_button["center"][1] + STORAGE_GRID_ANCHOR_OFFSET_Y,
    )
    return item_grid_centers(first_center, STORAGE_GRID_ROWS, STORAGE_GRID_COLS)


def find_template_center(screenshot, template_path, threshold):
    try:
        match = match_template(screenshot, load_template(template_path))
    except FileNotFoundError:
        return None

    return match["center"] if match["confidence"] >= threshold else None


def backpack_grid_centers(screenshot):
    """Slot centers of the backpack (7x3), anchored on the HERO title above it."""
    hero = find_template_center(screenshot, HERO_TITLE_TEMPLATE_PATH, MOUSE_REST_MATCH_THRESHOLD)

    if hero is None:
        return []

    first_center = (
        hero[0] + BACKPACK_GRID_OFFSET_FROM_HERO_TITLE[0],
        hero[1] + BACKPACK_GRID_OFFSET_FROM_HERO_TITLE[1],
    )
    return item_grid_centers(first_center, BACKPACK_GRID_ROWS, BACKPACK_GRID_COLS)


def scroll_backpack_to_top():
    """The backpack is read from its top rows, so scroll it there first; it may have moved."""
    centers = backpack_grid_centers(capture_window(GAME_HWND))

    if not centers:
        return False

    return input_controller.wheel_at_window_point(
        GAME_HWND, *centers[10], BACKPACK_SCROLL_TO_TOP_NOTCHES, label="backpack_to_top"
    )


def sort_backpack():
    """Sort the backpack, which also packs its items at the top, and show its top rows."""
    sorted_ok = click_button(BACKPACK_SORT_TEMPLATE_PATH, "backpack_sort")
    time.sleep(POST_STASH_SORT_WAIT_SECONDS)
    scroll_backpack_to_top()
    return sorted_ok


def load_soulstone_icon_templates():
    templates = []

    for path in SOULSTONE_ICON_TEMPLATES if isinstance(SOULSTONE_ICON_TEMPLATES, list) else []:
        try:
            templates.append(load_template(path))
        except FileNotFoundError:
            continue

    return templates


def slot_has_soulstone(screenshot, center, icon_templates):
    half = max(STORAGE_GRID_SLOT_WIDTH, STORAGE_GRID_SLOT_HEIGHT) // 2 + 2
    slot_img = crop(screenshot, (center[0] - half, center[1] - half, center[0] + half, center[1] + half))

    return slot_img is not None and any(
        match_template(slot_img, template)["confidence"] >= SOULSTONE_MATCH_THRESHOLD
        for template in icon_templates
    )


def find_soulstone_slots(screenshot):
    """Centers of the soulstones on the open stash tab."""
    icon_templates = load_soulstone_icon_templates()
    return [c for c in stash_grid_centers(screenshot) if slot_has_soulstone(screenshot, c, icon_templates)]


def find_backpack_soulstone_slots(screenshot):
    """Centers of the soulstones in the backpack."""
    icon_templates = load_soulstone_icon_templates()
    return [c for c in backpack_grid_centers(screenshot) if slot_has_soulstone(screenshot, c, icon_templates)]


def read_soulstone_difficulty(slot_center, context):
    """
    Hover a soulstone and read its difficulty from the tooltip title
    ("Soulstone - Torment"). Unknown titles are saved to the debug folder so a
    template for that difficulty can be added.
    """
    _client_x, _client_y, screen_x, screen_y, _scaling = screenshot_local_to_click_coordinates(
        GAME_HWND,
        slot_center[0],
        slot_center[1],
        label="soulstone_hover",
    )

    if not input_controller.hover_screen_point(screen_x, screen_y, label="soulstone_hover"):
        return None

    title_templates = {}

    for difficulty, path in (SOULSTONE_TITLE_TEMPLATES if isinstance(SOULSTONE_TITLE_TEMPLATES, dict) else {}).items():
        try:
            template = load_template(path)
        except FileNotFoundError:
            continue

        if template is not None:
            title_templates[difficulty] = template

    started = time.time()
    screenshot = None
    best_difficulty, best_confidence = None, 0.0

    # The tooltip takes a moment to open, so keep looking until it does.
    while time.time() - started < SOULSTONE_TOOLTIP_WAIT_SECONDS:
        time.sleep(0.2)

        try:
            screenshot = capture_window(GAME_HWND)
        except Exception as e:
            write_log(f"Soulstone tooltip screenshot failed | context={context} | error={e}")
            return None

        if screenshot is None:
            continue

        for difficulty, template in title_templates.items():
            confidence = match_template(screenshot, template)["confidence"]

            if confidence > best_confidence:
                best_difficulty, best_confidence = difficulty, confidence

        if best_confidence >= SOULSTONE_MATCH_THRESHOLD:
            return best_difficulty

    if screenshot is None:
        return None

    unknown_path = os.path.join(get_debug_dir(), "soulstone_unknown_tooltip.png")
    cv2.imwrite(unknown_path, screenshot)
    write_log(
        f"Soulstone difficulty not recognized | slot={slot_center} | "
        f"best={best_difficulty}:{best_confidence:.2f} | saved={unknown_path}"
    )
    return None


def scan_for_soulstones(location, find_slots, context):
    """
    Hover every soulstone that find_slots sees. Returns {(difficulty, location, slot_center)}
    for the ones whose difficulty was read.
    """
    try:
        screenshot = capture_window(GAME_HWND)
    except Exception as e:
        write_log(f"Soulstone scan skipped: screenshot failed | location={location} | error={e}")
        return set()

    if screenshot is None:
        return set()

    difficulties = set()
    slots = find_slots(screenshot)
    write_log(f"Soulstone scan | location={location} | soulstones={len(slots)} | context={context}")

    for slot_center in slots:
        difficulty = read_soulstone_difficulty(slot_center, context)
        write_log(
            f"Soulstone found | location={location} | slot={slot_center} | "
            f"difficulty={difficulty or 'unknown'} | context={context}"
        )

        if difficulty:
            difficulties.add((difficulty, location, slot_center))

    if slots:
        # Close the last soulstone tooltip before anything is read again.
        input_controller.rest_mouse(GAME_HWND, reason=f"soulstone_scan_done:{location}")

    return difficulties


def scan_open_stash_tab_for_soulstones(stash_name, context):
    return scan_for_soulstones(stash_name, find_soulstone_slots, context)


def scan_backpack_for_soulstones(context):
    scroll_backpack_to_top()
    return scan_for_soulstones("backpack", find_backpack_soulstone_slots, context)


def record_soulstone_scan(found, context):
    """found: {(difficulty, location, slot_center)} from scan_for_soulstones."""
    global soulstone_difficulties
    global soulstone_slots
    global soulstone_scan_time

    soulstone_slots = {}

    for difficulty, location, slot_center in found:
        soulstone_slots.setdefault(difficulty, []).append((location, slot_center))

    soulstone_difficulties = set(soulstone_slots)
    soulstone_scan_time = time.time()

    if found:
        stats.write(
            "soulstones",
            context=context,
            held=dict(Counter(difficulty for difficulty, _location, _slot in found)),
            in_backpack=sum(location == "backpack" for _difficulty, location, _slot in found),
        )

    write_log(
        f"Soulstone scan | context={context} | "
        f"difficulties={sorted(soulstone_difficulties) or 'none'}"
    )


def forget_soulstone_slots(reason):
    """Make the next soulstone scan a full one, after items were moved around."""
    global soulstone_scan_time

    soulstone_scan_time = 0.0
    write_log(f"Soulstone positions will be scanned again | reason={reason}")


def scan_stash_tabs_for_soulstones(context):
    """Visit the stash tabs only to look for soulstones (no Stash All)."""
    open_stash_panel()
    run_stash_stack_pass(None, context, press_stash_all=False)


def get_act_boss_route(difficulty, act):
    target = (difficulty, f"chapter_{act}", f"{act}-10")

    for route in AVAILABLE_LEVELS:
        if (route["difficulty"], route["chapter"], route["level"]) == target:
            boss_route = route.copy()
            boss_route["name"] = f"Act boss {difficulty} {act}-10"
            return boss_route

    return None


def find_act_boss_chest(screenshot):
    try:
        template = load_template(ACT_BOSS_CHEST_TEMPLATE)
    except FileNotFoundError:
        return None

    detections = detect_all_chests(screenshot, None, None, template)
    return max(detections, key=lambda det: det["confidence"]) if detections else None


def wait_for_act_boss_result(route):
    """
    Win: the red Act Boss Treasure Chest bubble appears (it comes with CLEAR).
    Loss: a CLEAR without that bubble (after a loss the game is already back on
    the previous stage), or no result before the timeout.
    """
    clear_template = load_template(CLEAR_TEMPLATE_PATH)
    started = time.time()
    clear_seen_at = None
    # A chest still showing from an earlier fight doesn't count; this fight's chest is
    # the one that appears after it is gone.
    chest_was_absent = False

    while time.time() - started < ACT_BOSS_FIGHT_TIMEOUT_SECONDS:
        try:
            screenshot = capture_window(GAME_HWND)
        except Exception as e:
            write_log(f"Act boss watch screenshot failed | error={e}")
            time.sleep(1.0)
            continue

        if screenshot is None:
            time.sleep(1.0)
            continue

        if find_act_boss_chest(screenshot) is None:
            chest_was_absent = True
        elif chest_was_absent:
            write_log(
                f"Act boss defeated | target={route_target_label(route)} | "
                f"seconds={time.time() - started:.0f}"
            )
            return "win"

        clear_visible, _clear_confidence, _match_info = detect_clear_screen(screenshot, clear_template)

        if clear_visible and clear_seen_at is None:
            clear_seen_at = time.time()

        if clear_seen_at is not None and time.time() - clear_seen_at > ACT_BOSS_CHEST_WAIT_SECONDS:
            write_log(
                f"Act boss lost: CLEAR without the act boss chest | "
                f"target={route_target_label(route)} | seconds={time.time() - started:.0f}"
            )
            return "loss"

        time.sleep(0.5)

    write_log(
        f"Act boss result timeout; treating as a loss | "
        f"target={route_target_label(route)} | timeout={ACT_BOSS_FIGHT_TIMEOUT_SECONDS:.0f}s"
    )
    return "loss"


def portal_shows_route_act(screenshot, route):
    """True when the PORTAL shows the route's difficulty and act (read only, no clicks)."""
    name, _anchor, confidence, _info = find_best_difficulty_anchor(screenshot)
    chapter = find_current_chapter(screenshot)[0]
    return name == route["difficulty"] and confidence >= DIFFICULTY_MATCH_THRESHOLD and chapter == route["chapter"]


def current_stage_in_view(screenshot, chapter):
    """The green (current) stage in the PORTAL view, read only: its level, or None."""
    dot = find_current_stage_dot(screenshot)
    return read_stage_label_next_to_dot(screenshot, dot, chapter)[0] if dot is not None else None


def press_boss_stage_again(route):
    """
    Press the boss stage straight from the PORTAL view the last fight left. After a fight
    the game goes back to the stage it left, but the PORTAL keeps showing the boss's
    difficulty and act, so no selecting or scrolling is needed; the view is only looked
    at to confirm that. Returns True/False once the stage was pressed, None when the
    view no longer shows it (then the full selection runs).
    """
    screenshot = capture_window(GAME_HWND)

    if screenshot is None or not portal_shows_route_act(screenshot, route):
        return None

    threshold = max(LEVEL_STRONG_ACCEPT_THRESHOLD, route.get("level_match_threshold", LEVEL_MATCH_THRESHOLD))
    return try_current_visible_level(GAME_HWND, route, load_template(route["level_template"]), threshold, "boss_repeat")


def attempt_act_boss(route, repeat=False):
    """
    One fight. The first fight on a stage selects the difficulty and act and finds the
    stage (the full check); a repeat presses the stage again from the current view.
    """
    write_log(f"Act boss attempt | target={route_target_label(route)} | repeat={repeat}")
    pressed = press_boss_stage_again(route) if repeat else None

    if pressed is None:
        if repeat:
            write_log(f"Act boss repeat: the PORTAL view moved; selecting the stage again | target={route_target_label(route)}")

        if not select_difficulty_and_chapter(GAME_HWND, route):
            return "unavailable"

        # A locked "-10" stage shows a padlock and no label, so the search fails.
        pressed = find_and_click_level_by_template(GAME_HWND, route)

    if not pressed:
        write_log(f"Act boss stage unavailable (locked or not found) | target={route_target_label(route)}")
        return "unavailable"

    return wait_for_act_boss_result(route)


def wait_until_back_from_boss_stage(route):
    """
    After a win the boss stage stays the current (green) one through CLEAR until the game
    goes back to the stage it left; pressing the boss stage before that is lost. True
    once it is no longer current.
    """
    back, _screenshot = wait_for_screen(
        lambda s: current_stage_in_view(s, route["chapter"]) != route["level"],
        ACT_BOSS_RETURN_TIMEOUT_SECONDS,
        interval=0.5,
    )

    if not back:
        write_log(f"Act boss stage still current after {ACT_BOSS_RETURN_TIMEOUT_SECONDS:.0f}s | target={route_target_label(route)}")

    return back


def open_act_boss_chest(outcome):
    """Open the act boss chest after a win, so the next win shows as a new chest."""
    if outcome != "win":
        return

    try:
        screenshot = capture_window(GAME_HWND)
    except Exception:
        screenshot = None

    chest = find_act_boss_chest(screenshot) if screenshot is not None else None

    if chest is not None:
        open_queued_chests(GAME_HWND, *chest["center_full"], "act_boss")


def soulstone_left(difficulty):
    """
    After a fight, look only at the slots where this difficulty's soulstones were seen,
    instead of scanning every tab. True while one is still there.
    """
    icon_templates = load_soulstone_icon_templates()

    for location, slot_center in soulstone_slots.get(difficulty, []):
        if location == "backpack":
            scroll_backpack_to_top()
        elif not click_stash_page_tab(GAME_HWND, capture_window(GAME_HWND), location):
            continue

        if slot_has_soulstone(capture_window(GAME_HWND), slot_center, icon_templates):
            return True

    return False


def stash_after_act_boss_run():
    """Stash the boss chests' loot once after all the fights; that pass re-scans soulstones."""
    scan_before = soulstone_scan_time

    if blue_chest_storage_enabled():
        run_backpack_to_storage_transfer(context="act_boss")

    if soulstone_scan_time == scan_before:
        scan_stash_tabs_for_soulstones("act_boss_scan")


def run_act_boss_attempts_if_enabled():
    """
    Spend soulstones on act bosses: hardest difficulty first, and within it the
    hardest unlocked act (3 -> 2 -> 1). A win re-enters the same "-10" stage
    while that difficulty still has soulstones; a loss drops to the next lower act.
    Stops after the configured number of fights, or when every soulstone is used
    with "use all soulstones". The game returns to the stage it left after each fight,
    and the PORTAL window is then left showing that stage.

    Only the first fight on a stage gets the full stage check; the fights after it go
    back to back, opening each boss chest but stashing only once at the end.
    """
    if not USE_SOULSTONES_FOR_ACT_BOSSES:
        return

    if time.time() - soulstone_scan_time > SOULSTONE_SCAN_MAX_AGE_SECONDS:
        scan_stash_tabs_for_soulstones("act_boss_scan")

    difficulties = [d for d in ACT_BOSS_DIFFICULTY_ORDER if d in soulstone_difficulties]

    if not difficulties:
        write_log("Act boss: no soulstones found; continuing the farm route.")
        return

    fight_limit = ACT_BOSS_USE_ALL_SAFETY_LIMIT if ACT_BOSS_USE_ALL_SOULSTONES else ACT_BOSS_MAX_ATTEMPTS
    write_log(
        f"Act boss run started | soulstone_difficulties={difficulties} | "
        f"use_all_soulstones={ACT_BOSS_USE_ALL_SOULSTONES} | fight_limit={fight_limit}"
    )
    run_started = time.time()
    attempts = 0
    results = []

    for difficulty in difficulties:
        for act in ACT_BOSS_ACT_ORDER:
            route = get_act_boss_route(difficulty, act)
            repeat = False

            while (
                route is not None
                and attempts < fight_limit
                and difficulty in soulstone_difficulties
            ):
                outcome = attempt_act_boss(route, repeat)

                if outcome == "unavailable":
                    break

                attempts += 1
                results.append(f"{difficulty} {act}-10 {outcome}")
                open_act_boss_chest(outcome)

                if not soulstone_left(difficulty):
                    soulstone_difficulties.discard(difficulty)
                    soulstone_slots.pop(difficulty, None)
                    write_log(f"Act boss: {difficulty} soulstones used up")

                if outcome == "loss":
                    break

                # Also after the last win, so nothing presses the farm stage before the game is back.
                if not wait_until_back_from_boss_stage(route):
                    break

                repeat = True

    if attempts >= fight_limit:
        write_log(f"Act boss run stopped at the fight limit | limit={fight_limit}")

    if attempts:
        stash_after_act_boss_run()

    write_log(
        f"Act boss run finished | attempts={attempts} | results={results or 'none'} | "
        f"soulstones_left={sorted(soulstone_difficulties) or 'none'}"
    )
    stats_chore(
        "boss_run",
        time.time() - run_started,
        attempts=attempts,
        results=results,
        soulstones_left=sorted(soulstone_difficulties),
    )

    if attempts:
        show_current_stage_in_portal(get_current_route())


def get_portal_map_region(img):
    _name, anchor, confidence, _info = find_best_difficulty_anchor(img)

    if anchor is None or confidence < DIFFICULTY_MATCH_THRESHOLD:
        return None

    dx1, dy1, dx2, dy2 = PORTAL_MAP_OFFSETS_FROM_DIFFICULTY_DROPDOWN
    return clamp_region(img, (anchor[0] + dx1, anchor[1] + dy1, anchor[0] + dx2, anchor[1] + dy2))


def find_current_stage_dot(img):
    """
    Center of the green-highlighted stage dot on the PORTAL map, or None when
    the current stage is not in view. A bright green pixel count tells whether
    it is in view; the green dot template then pins down where.
    """
    region = get_portal_map_region(img)

    if region is None:
        return None

    x1, y1, x2, y2 = region
    map_img = img[y1:y2, x1:x2]
    green = cv2.inRange(
        cv2.cvtColor(map_img, cv2.COLOR_BGR2HSV),
        CURRENT_STAGE_GREEN_HSV_LOWER,
        CURRENT_STAGE_GREEN_HSV_UPPER,
    )

    if cv2.countNonZero(green) < CURRENT_STAGE_GREEN_MIN_PIXELS:
        return None

    match = match_template(map_img, load_template(LEVEL_DOT_GREEN_TEMPLATE))

    if match["confidence"] < LEVEL_DOT_GREEN_MATCH_THRESHOLD:
        return None

    return (x1 + match["center"][0], y1 + match["center"][1])


def read_stage_label_next_to_dot(img, dot_center, chapter):
    """
    Name the stage whose label sits right of a stage dot ("3-1"). The current
    stage's label is green while the label templates are white, so both are
    compared in grayscale, where only the text shape counts.
    """
    x, y = dot_center
    box = img[max(0, y - 14):y + 14, x + 6:x + 70]

    if box.size == 0:
        return None, 0.0

    gray_box = cv2.cvtColor(box, cv2.COLOR_BGR2GRAY)
    best_level, best_confidence = None, 0.0
    checked = set()

    for route in AVAILABLE_LEVELS:
        if route["chapter"] != chapter or route["level"] in checked:
            continue

        checked.add(route["level"])

        try:
            template = cv2.cvtColor(load_template(route["level_template"]), cv2.COLOR_BGR2GRAY)
        except FileNotFoundError:
            continue

        if template.shape[0] > gray_box.shape[0] or template.shape[1] > gray_box.shape[1]:
            continue

        confidence = cv2.minMaxLoc(cv2.matchTemplate(gray_box, template, cv2.TM_CCOEFF_NORMED))[1]

        if confidence > best_confidence:
            best_level, best_confidence = route["level"], confidence

    if best_confidence < CURRENT_STAGE_LABEL_MATCH_THRESHOLD:
        return None, best_confidence

    return best_level, best_confidence


def find_current_stage_in_open_act(hwnd):
    """
    Look for the green current stage in the open act: as the map is now, then
    at its bottom and its top (the map has only those two scroll stops). The
    map is scrolled with the wheel only, so no stage is pressed.
    Returns (img, dot_center) or None.
    """
    img = capture_window(hwnd)
    dot = find_current_stage_dot(img)

    if dot is not None:
        return img, dot

    for direction in ("down", "up"):
        if not fast_scroll_map_boundary(hwnd, direction, FAST_SCROLL_REPEAT):
            return None

        time.sleep(FAST_SCROLL_PAUSE)
        img = capture_window(hwnd)
        dot = find_current_stage_dot(img)

        if dot is not None:
            return img, dot

    return None


def show_current_stage_in_portal(expected_route=None):
    """
    Leave the PORTAL window showing the stage the game went back to after a boss
    run: the flagged stage, drawn with a green highlight. It is only shown, never
    pressed. The farm route's difficulty and act are checked first, then every
    other difficulty and act, hardest first.
    Returns {"difficulty", "chapter", "level"} or None.
    """
    views = []

    if expected_route is not None:
        views.append((expected_route["difficulty"], expected_route["chapter"]))

    for difficulty in ACT_BOSS_DIFFICULTY_ORDER:
        for chapter in reversed(CHAPTER_ORDER):
            if (difficulty, chapter) not in views:
                views.append((difficulty, chapter))

    expected_label = route_target_label(expected_route) if expected_route is not None else "unknown"

    for difficulty, chapter in views:
        if difficulty not in DIFFICULTY_TEMPLATES or chapter not in CHAPTER_TEMPLATES:
            continue

        if not select_difficulty_and_chapter(GAME_HWND, {"difficulty": difficulty, "chapter": chapter}):
            continue

        found = find_current_stage_in_open_act(GAME_HWND)

        if found is None:
            write_log(f"Current stage not in this act | difficulty={difficulty} | chapter={chapter}")
            continue

        img, dot = found
        level, confidence = read_stage_label_next_to_dot(img, dot, chapter)
        back_where_left_off = (
            expected_route is not None
            and (difficulty, chapter, level)
            == (expected_route["difficulty"], expected_route["chapter"], expected_route.get("level"))
        )
        write_log(
            f"Current stage shown in PORTAL (not pressed) | difficulty={difficulty} | "
            f"chapter={chapter} | stage={level or 'label not read'} | "
            f"label_confidence={confidence:.2f} | dot={dot} | expected={expected_label} | "
            f"back_where_left_off={back_where_left_off}"
        )
        return {"difficulty": difficulty, "chapter": chapter, "level": level}

    write_log(f"Current stage highlight not found in any PORTAL view | expected={expected_label}")
    return None


def item_grade(screenshot, center):
    """
    Grade of the item in an inventory or Cube slot, or None for an empty slot. The grade
    is the background colour covering most of the slot's outer band (item art and the
    "Lv." text only cover part of it); a band with little colour is the dark Common one.
    """
    x, y = center
    inner = crop(screenshot, (x - 12, y - 12, x + 12, y + 12))

    if inner is None or inner.size == 0:
        return None

    gray = cv2.cvtColor(inner, cv2.COLOR_BGR2GRAY)

    if float(gray.std()) <= 12 and int(gray.max()) <= 110:
        return None

    square = crop(screenshot, (x - 17, y - 17, x + 18, y + 18))

    if square is None or square.shape[:2] != (35, 35):
        return None

    hsv = cv2.cvtColor(square, cv2.COLOR_BGR2HSV).reshape(-1, 3).astype(int)
    offsets_y, offsets_x = np.mgrid[-17:18, -17:18]
    band = ((np.abs(offsets_x) >= 12) | (np.abs(offsets_y) >= 12)).reshape(-1)
    hue, saturation, value = hsv[band, 0], hsv[band, 1], hsv[band, 2]

    celestial = (value > 190) & (hue >= 85) & (hue < 110)
    coloured = (value >= 45) & (saturation >= 50) & ~celestial
    labels = np.full(hue.shape, "", dtype=object)
    labels[celestial] = "celestial"
    labels[coloured & (hue >= 35) & (hue < 85)] = "uncommon"
    labels[coloured & (hue >= 85) & (hue < 125)] = "rare"
    labels[coloured & (hue >= 125) & (hue < 160)] = "arcana"
    labels[coloured & (hue >= 160) & (hue < 176)] = "beyond"
    labels[coloured & (hue >= 8) & (hue < 30)] = "legendary"
    labels[coloured & ((hue < 8) | (hue >= 176))] = "immortal"
    counted = labels[labels != ""]

    if len(counted) < 0.35 * band.sum():
        return "common"

    grades, counts = np.unique(counted, return_counts=True)
    return str(grades[counts.argmax()])


def item_is_locked(screenshot, center):
    """True when the slot shows the padlock badge (top-right corner); the player locks items with ALT + click."""
    x, y = center
    region = crop(screenshot, (x - 4, y - 20, x + 22, y + 2))

    try:
        badge = load_template(ITEM_LOCK_BADGE_TEMPLATE_PATH)
        mask = cv2.cvtColor(load_template(ITEM_LOCK_BADGE_MASK_PATH), cv2.COLOR_BGR2GRAY)
    except FileNotFoundError:
        return False

    if region is None or region.shape[0] < badge.shape[0] or region.shape[1] < badge.shape[1]:
        return False

    result = cv2.matchTemplate(region, badge, cv2.TM_CCOEFF_NORMED, mask=mask)
    return float(np.nan_to_num(result, nan=0, posinf=0, neginf=0).max()) >= ITEM_LOCK_MATCH_THRESHOLD


def backpack_is_full(screenshot):
    centers = backpack_grid_centers(screenshot)
    return bool(centers) and all(item_grade(screenshot, c) is not None for c in centers)


def count_items(screenshot, find_centers):
    return sum(item_grade(screenshot, c) is not None for c in find_centers(screenshot))


def click_button(template_path, label):
    """Click a button found by its template; False when it isn't on screen."""
    center = find_template_center(capture_window(GAME_HWND), template_path, BUTTON_MATCH_THRESHOLD)

    if center is None:
        write_log(f"Button not found | button={label} | template={template_path}")
        return False

    return click_window_point(GAME_HWND, *center, label=label, settle_seconds=0)


def wait_for_items_to_move(find_centers, before, timeout=1.0):
    """
    After Take All or Stash All, watch the grid until its item count has changed and
    holds for one more look. Returns the last screenshot.
    """
    counts = []

    def settled(screenshot):
        counts.append(count_items(screenshot, find_centers))
        return len(counts) > 1 and counts[-1] != before and counts[-1] == counts[-2]

    return wait_for_screen(settled, timeout)[1]


def sort_stash_tab(stash_name):
    sort_button = find_stash_sort_button(capture_window(GAME_HWND))

    if not sort_button.get("found") or sort_button.get("center") is None:
        write_log(f"Stash sort skipped: sort button not found | stash={stash_name}")
        return

    click_window_point(GAME_HWND, *sort_button["center"], label=f"stash_sort:{stash_name}", settle_seconds=0)
    time.sleep(POST_STASH_SORT_WAIT_SECONDS)


def tidy_stash_after_synthesis():
    """
    After a synthesis, sort the stash as a whole:
    1. on each of stash tabs 1-4, Take All into the backpack (it holds 104 items, far more
       than the 21 slots it shows);
    2. sort the backpack, which also packs its items at the top, and Stash All onto the next
       tab; repeat until the backpack's top is empty.
    Take All leaves the player's locked items where they are. Empty tabs get no Take All, and
    once the backpack is full the remaining tabs are left as they are.
    """
    write_log("Tidying the stash after Cube synthesis: take all, sort the backpack, stash again")
    pages = get_stash_stack_pages()
    # Tabs Take All couldn't empty because the backpack was full, and tabs left alone after that.
    unsorted_tabs = set()
    untouched_tabs = set()
    backpack_full = False
    scroll_backpack_to_top()

    for stash_name in pages:
        if backpack_full:
            untouched_tabs.add(stash_name)
            continue

        if not click_stash_page_tab(GAME_HWND, capture_window(GAME_HWND), stash_name):
            continue

        screenshot = capture_window(GAME_HWND)
        before = count_items(screenshot, stash_grid_centers)

        if before == 0:
            continue

        if click_button(STASH_TAKE_ALL_TEMPLATE_PATH, f"stash_take_all:{stash_name}"):
            screenshot = wait_for_items_to_move(stash_grid_centers, before)

        left = [c for c in stash_grid_centers(screenshot) if item_grade(screenshot, c) is not None]
        write_log(f"Take All from the stash tab | stash={stash_name} | items_left={len(left)}")

        # Take All leaves locked items behind; an unlocked one left means the backpack is full.
        if any(not item_is_locked(screenshot, c) for c in left):
            unsorted_tabs.add(stash_name)
            backpack_full = True

    backpack_has_items = True

    for stash_name in pages:
        if backpack_has_items:
            # Stash All leaves gaps where it took items; sorting packs the rest at the top.
            sort_backpack()
            backpack_has_items = count_items(capture_window(GAME_HWND), backpack_grid_centers) > 0
            write_log(f"Tidy | backpack sorted before {stash_name} | items_left={backpack_has_items}")

        # Once the backpack is empty, only tabs Take All couldn't empty still need a visit.
        if not backpack_has_items and stash_name not in unsorted_tabs:
            continue

        if not click_stash_page_tab(GAME_HWND, capture_window(GAME_HWND), stash_name):
            continue

        stashed = False

        if backpack_has_items:
            before = count_items(capture_window(GAME_HWND), stash_grid_centers)
            stashed = click_button(BACKPACK_TO_STORAGE_TEMPLATE_PATH, f"tidy_stash_all:{stash_name}")

            if stashed:
                wait_for_items_to_move(stash_grid_centers, before)

        if stash_name in unsorted_tabs or (stashed and stash_name in untouched_tabs):
            # The backpack filled up before this tab emptied; sort it on its own.
            sort_stash_tab(stash_name)

    if backpack_has_items:
        # Every tab is full: pack what is left at the top for the full-inventory check.
        sort_backpack()

    forget_soulstone_slots("the tidy moved every item")


def right_panel_center(screenshot, panel):
    """Center of the CUBE title, or of the PORTAL difficulty dropdown, when that panel shows."""
    if panel == "cube":
        return find_template_center(screenshot, CUBE_TITLE_TEMPLATE_PATH, CUBE_MATCH_THRESHOLD)

    _name, anchor, confidence, _info = find_best_difficulty_anchor(screenshot)
    return anchor if confidence >= DIFFICULTY_MATCH_THRESHOLD else None


def show_hidden_panels(screenshot):
    """Press the battle bar's button when it has hidden every panel. Returns the latest screenshot."""
    button = find_template_center(screenshot, PANELS_HIDDEN_BUTTON_TEMPLATE_PATH, PANELS_HIDDEN_BUTTON_MATCH_THRESHOLD)

    if button is None:
        return screenshot

    write_log("The game's panels are hidden; showing them again")

    # The first click on an inactive game window may only activate it, hence the retry.
    for attempt in (1, 2):
        click_window_point(GAME_HWND, button[0], button[1], label=f"show_panels_{attempt}", settle_seconds=0)
        shown, screenshot = wait_for_screen(
            lambda s: find_template_center(s, HERO_TITLE_TEMPLATE_PATH, MOUSE_REST_MATCH_THRESHOLD) is not None,
            1.5,
        )

        if shown:
            break

    return screenshot


def stash_panel_is_open(screenshot):
    return find_template_center(screenshot, STASH_TAKE_ALL_TEMPLATE_PATH, BUTTON_MATCH_THRESHOLD) is not None


def open_stash_panel():
    """Open the STASH panel with the HERO panel's round button when it is closed."""
    screenshot = show_hidden_panels(capture_window(GAME_HWND))

    if stash_panel_is_open(screenshot):
        return True

    hero = find_template_center(screenshot, HERO_TITLE_TEMPLATE_PATH, MOUSE_REST_MATCH_THRESHOLD)

    if hero is None:
        write_log("STASH panel not opened: HERO panel not found")
        return False

    dx, dy = HERO_PANEL_BUTTON_OFFSETS["stash"]

    # The first click on an inactive game window may only activate it, hence the retry.
    for attempt in (1, 2):
        click_window_point(
            GAME_HWND, hero[0] + dx, hero[1] + dy, label=f"open_stash_panel_{attempt}", settle_seconds=0
        )

        if wait_for_screen(stash_panel_is_open, 1.5)[0]:
            write_log("STASH panel was closed; opened it")
            return True

    write_log("STASH panel could not be opened")
    return False


def switch_right_panel(panel):
    """Show the Cube or PORTAL on the right with the HERO panel's round buttons."""
    screenshot = show_hidden_panels(capture_window(GAME_HWND))

    for attempt in (1, 2):
        center = right_panel_center(screenshot, panel)

        if center is not None:
            return center

        hero = find_template_center(screenshot, HERO_TITLE_TEMPLATE_PATH, MOUSE_REST_MATCH_THRESHOLD)

        if hero is None:
            write_log(f"Panel switch failed: HERO panel not found | panel={panel}")
            return None

        # The first click on an inactive game window may only activate it, hence the retry.
        dx, dy = HERO_PANEL_BUTTON_OFFSETS[panel]
        click_window_point(
            GAME_HWND, hero[0] + dx, hero[1] + dy, label=f"open_{panel}_panel_{attempt}", settle_seconds=0
        )
        _shown, screenshot = wait_for_screen(lambda s: right_panel_center(s, panel) is not None, 1.5)

    center = right_panel_center(screenshot, panel)

    if center is None:
        write_log(f"Panel switch failed | panel={panel}")

    return center


def cube_point(cube, name):
    dx, dy = CUBE_OFFSETS[name]
    return cube[0] + dx, cube[1] + dy


def cube_click(cube, name):
    """Click a Cube control; callers watch the screen for the effect instead of a fixed wait."""
    x, y = cube_point(cube, name)
    return click_window_point(GAME_HWND, x, y, label=f"cube_{name}", settle_seconds=0)


def cube_shows(screenshot, cube, template_path, near):
    """True when a label or icon template shows near one of the Cube's controls."""
    x, y = cube_point(cube, near)
    region = crop(screenshot, (x - 50, y - 16, x + 50, y + 16))

    try:
        template = load_template(template_path)
    except FileNotFoundError:
        return False

    if region is None or region.shape[0] < template.shape[0] or region.shape[1] < template.shape[1]:
        return False

    return match_template(region, template)["confidence"] >= CUBE_MATCH_THRESHOLD


def cube_includes_stash(screenshot, cube):
    return cube_shows(screenshot, cube, CUBE_INCLUDE_STASH_ON_TEMPLATE_PATH, "include_stash_toggle")


def wait_for_cube_label(cube, template_path, near, timeout=2.0):
    """Re-check a Cube label until it shows; it fades in after the panel opens or a pick."""
    return wait_for_screen(lambda s: cube_shows(s, cube, template_path, near), timeout)


def choose_cube_option(cube, label_path, dropdown, option):
    """Pick a dropdown option unless its label already shows; True once it shows."""
    if wait_for_cube_label(cube, label_path, dropdown)[0]:
        return True

    cube_click(cube, dropdown)
    time.sleep(0.6)
    cube_click(cube, option)
    shown, screenshot = wait_for_cube_label(cube, label_path, dropdown)

    if not shown:
        cv2.imwrite(os.path.join(get_debug_dir(), "cube_setup_failed.png"), screenshot)
        write_log(f"Cube setup failed | setting={option} | saved=cube_setup_failed.png")

    return shown


def include_stash_in_cube(cube):
    """Loot is stashed, so Auto Fill has to take from the stash too."""
    if cube_includes_stash(capture_window(GAME_HWND), cube):
        return True

    cube_click(cube, "include_stash_toggle")

    if not wait_for_screen(lambda s: cube_includes_stash(s, cube), 1.0)[0]:
        write_log("Cube setup failed | could not include stash items")
        return False

    return True


def prepare_cube(cube):
    """Synthesis mode with stash items included."""
    return choose_cube_option(
        cube, CUBE_MODE_SYNTHESIS_TEMPLATE_PATH, "mode_dropdown", "mode_synthesis"
    ) and include_stash_in_cube(cube)


def cube_grid_centers(cube):
    return [(cube[0] + dx, cube[1] + dy) for dy in CUBE_GRID_ROWS for dx in CUBE_GRID_COLUMNS]


def read_cube_grid(screenshot, cube):
    return [item_grade(screenshot, center) for center in cube_grid_centers(cube)]


def cube_grid_has_soulstone(screenshot, cube):
    icon_templates = load_soulstone_icon_templates()
    return any(slot_has_soulstone(screenshot, center, icon_templates) for center in cube_grid_centers(cube))


def wait_for_cube_grid(cube, condition, timeout):
    """
    Read the Cube grid until condition(grids read so far) is true or the timeout passes.
    Returns (condition_met, last_grid, last_screenshot).
    """
    grids = []

    def check(screenshot):
        grids.append(read_cube_grid(screenshot, cube))
        return condition(grids)

    met, screenshot = wait_for_screen(check, timeout)
    return met, grids[-1] if grids else [None] * 9, screenshot


def grid_full_and_steady(grids):
    return len(grids) > 1 and all(grids[-1]) and grids[-1] == grids[-2]


def grid_shows_result(input_grade):
    """
    Condition for wait_for_cube_grid: only the middle cell holds an item, and it isn't one
    of the 9 inputs (the result is a grade higher), on two reads in a row.
    """
    def shows_result(grid):
        middle = grid[CUBE_RESULT_CELL]
        others = [grade for i, grade in enumerate(grid) if i != CUBE_RESULT_CELL]
        return middle is not None and middle != input_grade and not any(others)

    return lambda grids: len(grids) > 1 and shows_result(grids[-1]) and shows_result(grids[-2])


def grid_empty(grids):
    return not any(grids[-1])


def cube_category_selected(screenshot, cube, category):
    return cube_shows(screenshot, cube, CUBE_FILL_ICON_TEMPLATE_PATHS[category], "auto_fill_icon")


def select_cube_category(cube, category):
    """Pick the Auto Fill category from its menu, unless the button already shows it."""
    if cube_category_selected(capture_window(GAME_HWND), cube, category):
        return True

    cube_click(cube, "auto_fill_menu")
    time.sleep(0.5)
    cube_click(cube, category)
    return wait_for_screen(lambda s: cube_category_selected(s, cube, category), 1.0)[0]


def synthesize_category(cube, category):
    """
    Auto Fill one category and synthesize while it fills 9 items of one grade. What Auto Fill
    takes is up to the game's settings. Anything else is returned to the inventory.
    """
    if not select_cube_category(cube, category):
        write_log(f"Cube synthesis skipped: Auto Fill category not selected | category={category}")
        return 0

    synthesized = 0

    for _ in range(AUTO_SYNTHESIS_MAX_ROUNDS):
        cube_click(cube, "auto_fill")
        # A full grid counts as soon as it holds still; a short fill is read at the timeout.
        _full, grid, screenshot = wait_for_cube_grid(cube, grid_full_and_steady, 1.0)
        filled = [grade for grade in grid if grade]
        synthesizable = len(filled) == 9 and len(set(filled)) == 1

        # The game keeps soulstones out of Auto Fill; boss runs need them, so check anyway.
        if synthesizable and cube_grid_has_soulstone(screenshot, cube):
            write_log(f"Cube synthesis refused: a soulstone is in the grid | category={category}")
            synthesizable = False

        if synthesizable:
            cube_click(cube, "synthesize")
            # A finished synthesis leaves its one result in the middle cell.
            done, grid, screenshot = wait_for_cube_grid(cube, grid_shows_result(filled[0]), 3.0)
            result = grid[CUBE_RESULT_CELL]

            if not done:
                cv2.imwrite(os.path.join(get_debug_dir(), "cube_after_synthesize.png"), screenshot)
                write_log(
                    f"Cube synthesis stopped: unexpected grid after synthesize | category={category} | "
                    f"grid={grid} | saved=cube_after_synthesize.png"
                )
                cube_click(cube, "return_items")
                wait_for_cube_grid(cube, grid_empty, 1.5)
                break

            synthesized += 1
            write_log(f"Cube synthesis | category={category} | 9 x {filled[0]} -> 1 x {result}")
            # Move the result into the inventory before the next Auto Fill.
            cube_click(cube, "return_items")

            if not wait_for_cube_grid(cube, grid_empty, 1.5)[0]:
                write_log(f"Cube synthesis stopped: result could not be taken out | category={category}")
                break

            continue

        if filled:
            cube_click(cube, "return_items")
            wait_for_cube_grid(cube, grid_empty, 1.5)

        write_log(
            f"Cube synthesis done for category | category={category} | synthesized={synthesized} | "
            f"last_fill={len(filled)} x {sorted(set(filled)) or 'nothing'}"
        )
        break

    return synthesized


def cube_retry_wait_seconds():
    """Seconds left before the Cube is tried again after a run that combined nothing."""
    if last_empty_synthesis_at is None:
        return 0.0

    return max(0.0, AUTO_SYNTHESIS_RETRY_MINUTES * 60 - (time.time() - last_empty_synthesis_at))


def run_auto_synthesis_if_inventory_full(context, inventory_full=False):
    """
    When the backpack is full, synthesize Equipment, Materials and Accessories in the Cube,
    each until Auto Fill can't make a full set, and switch the right panel back to PORTAL.
    With inventory_full the game has already said so (INVEN FULL), so the backpack isn't read.
    Returns True when anything was synthesized.
    """
    global last_empty_synthesis_at

    if not AUTO_SYNTHESIS_ENABLED:
        return False

    if last_empty_synthesis_at is not None:
        retry_in = AUTO_SYNTHESIS_RETRY_MINUTES * 60 - (time.time() - last_empty_synthesis_at)

        if retry_in > 0:
            write_log(
                f"Cube synthesis check skipped: the last run found nothing to synthesize | "
                f"retry_in={retry_in:.0f}s | context={context}"
            )
            return False

    if not inventory_full:
        scroll_backpack_to_top()
        screenshot = capture_window(GAME_HWND)

        if not backpack_grid_centers(screenshot):
            write_log(f"Cube synthesis check skipped: backpack not visible (HERO title not found) | context={context}")
            return False

        if not backpack_is_full(screenshot):
            return False

    write_log(f"Inventory full; running Cube synthesis | context={context}")
    run_started = time.time()
    by_category = {}
    synthesized = 0
    cube = switch_right_panel("cube")

    try:
        if cube is not None and prepare_cube(cube):
            # Start with the category Auto Fill already shows; that saves opening its menu.
            screenshot = capture_window(GAME_HWND)
            categories = sorted(
                AUTO_SYNTHESIS_CATEGORIES,
                key=lambda category: not cube_category_selected(screenshot, cube, category),
            )

            for category in categories:
                by_category[category] = synthesize_category(cube, category)
                synthesized += by_category[category]
    finally:
        if switch_right_panel("portal") is None:
            write_log("WARNING: could not switch the right panel back to PORTAL")
        input_controller.rest_mouse(GAME_HWND, reason="cube_synthesis_done")

    last_empty_synthesis_at = None if synthesized else time.time()
    write_log(f"Cube synthesis finished | synthesized={synthesized} | context={context}")
    stats_chore("cube", time.time() - run_started, context=context, synthesized=synthesized, by_category=by_category)
    return synthesized > 0


def find_goblin_coin_slots(screenshot):
    """Backpack slots (of the rows shown) holding a Goblin Coin stack."""
    template = load_template(GOBLIN_COIN_TEMPLATE_PATH)
    found = []

    for center in backpack_grid_centers(screenshot):
        slot = crop(screenshot, (center[0] - 19, center[1] - 19, center[0] + 20, center[1] + 20))

        if (
            slot is not None
            and slot.shape[0] >= template.shape[0]
            and slot.shape[1] >= template.shape[1]
            and match_template(slot, template)["confidence"] >= GOBLIN_COIN_MATCH_THRESHOLD
        ):
            found.append(center)

    return found


def gold_chest_bubble_shown(screenshot):
    return screenshot is not None and find_template_center(
        screenshot, CHEST_BUBBLE_TEMPLATES["dungeon_gold"], CHEST_BUBBLE_KIND_THRESHOLDS["dungeon_gold"]
    ) is not None


def show_backpack_page(page):
    """Show backpack rows 3*page to 3*page+2 (page 0 is its top)."""
    scroll_backpack_to_top()

    if page == 0:
        return True

    centers = backpack_grid_centers(capture_window(GAME_HWND))

    if not centers:
        return False

    return input_controller.wheel_at_window_point(
        GAME_HWND, *centers[10], -BACKPACK_PAGE_NOTCHES * page, label=f"backpack_page_{page}"
    )


def goblin_coin_pages(all_pages):
    """{page: [slots]} of the backpack pages that hold Goblin Coins: every page, or only the top."""
    pages = {}

    for page in range(BACKPACK_PAGES if all_pages else 1):
        if not show_backpack_page(page):
            break

        slots = find_goblin_coin_slots(capture_window(GAME_HWND))

        if slots:
            pages[page] = slots

    if all_pages:
        scroll_backpack_to_top()

    return pages


def cube_grid_coin_cells(screenshot, cube):
    """(grid cells holding Goblin Coins, grid cells holding anything else)."""
    template = load_template(GOBLIN_COIN_TEMPLATE_PATH)
    coins = others = 0

    for center, grade in zip(cube_grid_centers(cube), read_cube_grid(screenshot, cube)):
        if grade is None:
            continue

        cell = crop(screenshot, (center[0] - 19, center[1] - 19, center[0] + 20, center[1] + 20))

        if (
            cell is not None
            and cell.shape[0] >= template.shape[0]
            and cell.shape[1] >= template.shape[1]
            and match_template(cell, template)["confidence"] >= GOBLIN_COIN_MATCH_THRESHOLD
        ):
            coins += 1
        else:
            others += 1

    return coins, others


def add_coin_stack_to_cube(cube, slot, cells):
    """
    ALT + right-click moves one coin of a stack into the next grid cell, and a click once the whole
    stack is in takes it all back out. So click while the grid grows; when a click empties this
    stack's cells again, put back exactly the coins it held. Returns the coin cells filled now.
    """
    start, added = cells, 0

    while start + added < CUBE_GRID_CELLS:
        input_controller.click_window_point_holding(
            GAME_HWND, slot[0], slot[1], "alt", label="goblin_coin_to_cube", button="right"
        )
        time.sleep(0.3)
        now = cube_grid_coin_cells(capture_window(GAME_HWND), cube)[0]

        if now > start + added:
            added = now - start
            continue

        # The stack was all in, and that click took it out again: put its coins back.
        for _ in range(added):
            input_controller.click_window_point_holding(
                GAME_HWND, slot[0], slot[1], "alt", label="goblin_coin_back_to_cube", button="right"
            )
            time.sleep(0.3)

        break

    return cube_grid_coin_cells(capture_window(GAME_HWND), cube)[0]


def convert_cube_grid_to_gold(cube):
    """Press convert and confirm the game's warning (unless its "Don't ask again" was ticked). True once the grid is empty."""
    cube_click(cube, "alchemy_convert")

    def alchemy_warning_shown(shot):
        return find_template_center(shot, ALCHEMY_WARNING_TEXT_TEMPLATE_PATH, ALCHEMY_MATCH_THRESHOLD) is not None

    _settled, screenshot = wait_for_screen(
        lambda shot: alchemy_warning_shown(shot) or not any(read_cube_grid(shot, cube)), 2.0
    )

    # Only that warning ("Items will be removed by alchemy that cannot be recovered.") is confirmed.
    if screenshot is not None and alchemy_warning_shown(screenshot):
        confirm = find_template_center(screenshot, ALCHEMY_CONFIRM_TEMPLATE_PATH, ALCHEMY_MATCH_THRESHOLD)

        if confirm is not None:
            click_window_point(GAME_HWND, *confirm, label="alchemy_warning_confirm", settle_seconds=0)

    return wait_for_cube_grid(cube, grid_empty, 3.0)[0]


def alchemize_goblin_coins(cube, pages):
    """
    In the open Cube: Alchemy, an empty grid, up to 9 coins in, a grid of coins only, convert;
    again while coins are left. Returns (outcome, coins converted).
    """
    if not choose_cube_option(cube, CUBE_MODE_ALCHEMY_TEMPLATE_PATH, "mode_dropdown", "mode_alchemy"):
        return "alchemy_not_selected", 0

    converted = 0

    for _round in range(GOBLIN_COIN_MAX_ROUNDS):
        # Alchemy turns ANY item into gold, so nothing but the coins may be in the grid.
        if any(read_cube_grid(capture_window(GAME_HWND), cube)):
            cube_click(cube, "return_items")

            if not wait_for_cube_grid(cube, grid_empty, 1.5)[0]:
                return "grid_not_empty", converted

        cells = 0

        for page in sorted(pages):
            show_backpack_page(page)

            # A stack with coins in the grid shows a tick and no longer matches, so each is taken once.
            for slot in find_goblin_coin_slots(capture_window(GAME_HWND)):
                if cells >= CUBE_GRID_CELLS:
                    break

                cells = add_coin_stack_to_cube(cube, slot, cells)

        scroll_backpack_to_top()
        input_controller.rest_mouse(GAME_HWND, reason="goblin_coins_in_cube")
        screenshot = capture_window(GAME_HWND)
        coins, others = cube_grid_coin_cells(screenshot, cube)

        if others or not coins:
            stats.save_picture("goblin-coins-grid-check", screenshot)
            write_log(f"Goblin Coins not converted: the grid check failed | coins={coins} | other_items={others}")

            if coins or others:
                cube_click(cube, "return_items")
                wait_for_cube_grid(cube, grid_empty, 1.5)

            return ("grid_check_failed" if others or not converted else "converted"), converted

        if not convert_cube_grid_to_gold(cube):
            stats.save_picture("goblin-coins-not-converted", capture_window(GAME_HWND))
            return "grid_not_cleared", converted

        converted += coins
        write_log(f"Goblin Coins converted to gold | coins={coins} | total={converted}")

        if coins < CUBE_GRID_CELLS:
            break

        # A full grid: there may be more.
        pages = goblin_coin_pages(True)

        if not pages:
            break

    return "converted", converted


def convert_goblin_coins(context):
    """
    Goblin Coins (from Gold Smelter chests) are only good for Alchemy, so turn them into gold before
    they reach the stash. After a Gold Smelter chest was opened every backpack page is searched;
    otherwise only its top rows. Returns the coins converted.
    """
    global goblin_coins_expected

    all_pages = goblin_coins_expected
    goblin_coins_expected = False
    pages = goblin_coin_pages(all_pages)

    if not pages:
        if all_pages:
            write_log(f"Goblin Coins: none found in the backpack | context={context}")

        return 0

    started = time.time()
    write_log(
        f"Goblin Coins in the backpack; converting them to gold in the Cube's Alchemy | "
        f"stacks={sum(len(slots) for slots in pages.values())} | pages={sorted(pages)} | context={context}"
    )
    cube = switch_right_panel("cube")
    outcome, converted = "cube_not_opened", 0

    try:
        if cube is not None:
            outcome, converted = alchemize_goblin_coins(cube, pages)
    finally:
        if cube is not None:
            choose_cube_option(cube, CUBE_MODE_SYNTHESIS_TEMPLATE_PATH, "mode_dropdown", "mode_synthesis")

        switch_right_panel("portal")
        input_controller.rest_mouse(GAME_HWND, reason="goblin_coins_done")

    write_log(f"Goblin Coins | outcome={outcome} | coins_converted={converted} | context={context}")
    stats_chore("goblin_coins", time.time() - started, outcome=outcome, coins=converted, context=context)
    return converted


def inventory_full_shown(screenshot):
    """True when a chest bubble shows the game's INVEN FULL label: every backpack slot is taken."""
    if screenshot is None:
        return False

    try:
        template = load_template(INVENTORY_FULL_LABEL_TEMPLATE_PATH)
    except FileNotFoundError:
        return False

    for region_name in BATTLE_SEARCH_REGION_NAMES:
        x1, y1, x2, y2 = REGIONS[region_name]
        band = screenshot[y1:y2, x1:x2]

        if band.shape[0] < template.shape[0] or band.shape[1] < template.shape[1]:
            continue

        if match_template(band, template)["confidence"] >= INVENTORY_FULL_MATCH_THRESHOLD:
            return True

    return False


def cube_can_take_full_inventory():
    return AUTO_SYNTHESIS_ENABLED and cube_retry_wait_seconds() <= 0


def go_straight_to_cube(context):
    """
    The inventory is full (INVEN FULL): skip the chests and the stash pass and synthesize in
    the Cube, then tidy so the freed space reaches the stash. True when the Cube freed space.
    """
    write_log(
        f"Inventory full (INVEN FULL on the chest bubbles); skipping the chests and the stash pass, "
        f"going straight to the Cube | context={context}"
    )
    started = time.time()
    freed = run_auto_synthesis_if_inventory_full(context, inventory_full=True)

    if freed:
        tidy_started = time.time()
        tidy_stash_after_synthesis()
        stats_chore("tidy", time.time() - tidy_started)
    else:
        write_log(
            "WARNING: inventory full and the Cube found nothing to combine; chests can't open "
            "until space is freed in the backpack or stash"
        )

    stats.write("inventory_full", context=context, freed=freed, seconds=round(time.time() - started, 1))
    return freed


def run_backpack_to_storage_transfer(context="blue_chest"):
    wait_seconds = config_non_negative_float("post_blue_chest_storage_wait_seconds", 0.8)

    write_log(f"Starting backpack-to-storage transfer | context={context}")
    time.sleep(wait_seconds)
    stats_loot(context)
    convert_goblin_coins(context)

    # Guardrail: with the inventory full, Stash All has nowhere to go; the Cube comes first.
    if (
        cube_can_take_full_inventory()
        and inventory_full_shown(capture_window(GAME_HWND))
        and go_straight_to_cube(context)
    ):
        return True

    template = load_backpack_to_storage_template(context)

    if template is None:
        return False

    transferred = transfer_backpack_to_storage(template, context)

    if run_auto_synthesis_if_inventory_full(context):
        # Synthesis freed stash space; sort the stash and the backpack together into it.
        tidy_started = time.time()
        tidy_stash_after_synthesis()
        stats_chore("tidy", time.time() - tidy_started)

    return transferred


def transfer_backpack_to_storage(template, context):
    open_stash_panel()

    if STACK_STASH_AFTER_TRANSFER:
        return run_stash_stack_pass(template, context)

    screenshot = capture_window(GAME_HWND)

    if screenshot is None:
        write_log(f"Storage transfer skipped: screenshot failed | context={context}")
        return False

    screenshot = ensure_storage_stash_has_space(GAME_HWND, screenshot)

    if screenshot is None:
        write_log(
            f"Storage transfer skipped: no available stash page confirmed | context={context}"
        )
        return False

    return click_backpack_to_storage_button(screenshot, template, context)


def click_backpack_to_storage_button(screenshot, template, context):
    threshold = config_non_negative_float("backpack_to_storage_match_threshold", 0.80)
    post_click_wait = config_non_negative_float("post_storage_click_wait_seconds", 0.8)

    # The storage/backpack button appears in the hero panel, not battle_bottom.
    x1, y1, x2, y2 = REGIONS.get("hero_panel", (0, 220, 640, 680))
    region_img = crop(screenshot, (x1, y1, x2, y2))

    if region_img is None:
        write_log(f"Storage transfer skipped: hero_panel crop failed | context={context}")
        return False

    match = match_template(region_img, template)
    confidence = match["confidence"]

    write_log(
        f"Storage button search | region=hero_panel | "
        f"confidence={confidence:.2f} | threshold={threshold:.2f} | context={context}"
    )

    if confidence < threshold:
        write_log(
            f"Storage button not found; skipping | "
            f"region=hero_panel | confidence={confidence:.2f} | "
            f"threshold={threshold:.2f} | context={context}"
        )
        return False

    center_x, center_y = match["center"]
    local_x = x1 + center_x
    local_y = y1 + center_y

    write_log(
        f"Storage button found | region=hero_panel | "
        f"confidence={confidence:.2f} | center=({local_x}, {local_y}) | context={context}"
    )

    click_ok = click_window_point(GAME_HWND, local_x, local_y, label="backpack_to_storage", settle_seconds=0)

    if not click_ok:
        write_log(f"Backpack-to-storage click failed safely | context={context}")
        return False

    time.sleep(post_click_wait)

    write_log(f"Backpack-to-storage click completed | context={context}")
    return True


def blue_chest_storage_enabled():
    return env_flag(
        "MAATBH_MOVE_TO_STORAGE",
        config_bool("move_backpack_to_storage_after_blue_chest", True)
    )


def try_move_backpack_to_storage_after_blue_chest():
    if not blue_chest_storage_enabled():
        write_log("Storage transfer disabled by GUI/config; skipping.")
        return False

    return run_backpack_to_storage_transfer(context="blue_chest")


def stash_and_fight_after_blue_chest():
    try_move_backpack_to_storage_after_blue_chest()
    run_act_boss_attempts_if_enabled()


def blue_chest_predates_stage():
    seconds_on_stage = time.time() - route_start_time

    if seconds_on_stage >= STAGE_FIRST_CHEST_MIN_SECONDS:
        return False

    write_log(f"Blue chest queued before this stage; opened it and staying | seconds_on_stage={seconds_on_stage:.0f}")
    return True


def blue_chest_still_queued():
    """
    True when the blue chest is still there after opening it, for example because the
    backpack is full. Stops as soon as it is gone.
    """
    blue_template = load_template("templates/general/chest_blue.png")
    brown_template = load_template("templates/general/chest_brown.png")
    opened, _screenshot = wait_for_screen(
        lambda s: not any(d["type"] == "blue" for d in detect_all_chests(s, blue_template, brown_template)),
        BLUE_CHEST_OPEN_TIMEOUT_SECONDS,
    )

    if not opened:
        write_log("WARNING: the blue chest did not open; staying on this stage until it does")

    return not opened


def try_move_backpack_to_storage_after_non_blue_box():
    if not MOVE_BACKPACK_TO_STORAGE_AFTER_NON_BLUE_BOX:
        write_log("Storage transfer after non-blue box disabled by GUI/config; skipping.")
        return False

    if GAME_HWND is None:
        write_log("Storage transfer after non-blue box skipped: game window unavailable.")
        return False

    if bot_state not in {STATE_LOOK_FOR_BOSS, STATE_LOOK_FOR_BLUE_DROP}:
        write_log(
            f"Storage transfer after non-blue box skipped: "
            f"state_not_same_level_observation:{bot_state}"
        )
        return False

    if state_memory.blue_drop_handled_this_route:
        write_log(
            "Storage transfer after non-blue box skipped: blue drop already handled this route."
        )
        return False

    if state_memory.post_clear_wait_started_at > 0:
        write_log(
            "Storage transfer after non-blue box skipped: post-clear reward wait is active."
        )
        return False

    if state_memory.reward_navigation_interruption is not None:
        write_log(
            "Storage transfer after non-blue box skipped: reward navigation interruption is active."
        )
        return False

    write_log("Starting storage transfer after non-blue box.")
    transfer_ok = run_backpack_to_storage_transfer(context="non_blue_box")

    if transfer_ok:
        write_log("Storage transfer completed after non-blue box.")
    else:
        write_log("Storage transfer skipped/failed after non-blue box.")

    return transfer_ok


def click_blue_chest_once(hwnd, detections):
    """
    Click the highest-confidence blue chest safely.

    Safety logic:
    - Blue chest is expected to be left of brown chest.
    - Click target is placed inside the left-middle part of the blue chest.
    - If a brown chest is detected to the right, make sure the click point is
      clearly left of the brown chest's left edge.
    """
    blue_detections = [d for d in detections if d["type"] == "blue"]

    if not blue_detections:
        write_log("CLICK FAILED: no blue chest detection available.")
        return False

    best_blue = max(blue_detections, key=lambda d: d["confidence"])

    blue_center_x, blue_center_y = best_blue["center_full"]
    blue_w, blue_h = best_blue["size"]

    blue_left = blue_center_x - blue_w // 2
    blue_right = blue_center_x + blue_w // 2
    blue_top = blue_center_y - blue_h // 2
    blue_bottom = blue_center_y + blue_h // 2

    # Dynamic margin based on actual detected chest size.
    safety_margin = max(4, int(0.12 * blue_w))

    # Since blue is always left of brown, click slightly left of blue center.
    # This keeps the click away from the brown chest.
    local_x = int(blue_left + 0.38 * blue_w)
    local_y = int(blue_top + 0.50 * blue_h)

    # Optional small upward bias if the clickable part is visually higher.
    local_y -= int(0.08 * blue_h)

    brown_detections = [d for d in detections if d["type"] == "brown"]

    nearest_brown_on_right = None
    nearest_brown_left = None

    for brown in brown_detections:
        brown_center_x, _brown_center_y = brown["center_full"]
        brown_w, _brown_h = brown["size"]

        brown_left = brown_center_x - brown_w // 2

        # Only care about brown chests to the right of the blue chest.
        if brown_center_x > blue_center_x:
            if nearest_brown_left is None or brown_left < nearest_brown_left:
                nearest_brown_left = brown_left
                nearest_brown_on_right = brown

    if nearest_brown_on_right is not None:
        brown_center_x, _brown_center_y = nearest_brown_on_right["center_full"]
        brown_w, _brown_h = nearest_brown_on_right["size"]

        brown_left = brown_center_x - brown_w // 2

        # The click point must be safely left of the brown chest's left edge.
        max_safe_x = brown_left - safety_margin

        if local_x >= max_safe_x:
            old_x = local_x
            local_x = max(blue_left + safety_margin, max_safe_x)

            write_log(
                f"Adjusted blue click away from brown chest | "
                f"old_x={old_x} | new_x={local_x} | "
                f"brown_left={brown_left} | margin={safety_margin}"
            )

        # If even the adjusted point is outside/unsafe, skip the click.
        if local_x < blue_left or local_x > blue_right:
            write_log(
                f"CLICK BLOCKED: no safe blue click point | "
                f"blue_box=({blue_left},{blue_top})-({blue_right},{blue_bottom}) | "
                f"brown_left={brown_left} | target=({local_x},{local_y})"
            )
            return False

    mouse_before_x, mouse_before_y = get_mouse_position()

    window_rect = win32gui.GetWindowRect(hwnd)
    client_origin = safe_client_origin(hwnd)
    client_x, client_y, screen_x, screen_y, scaling_status = screenshot_local_to_click_coordinates(
        hwnd,
        local_x,
        local_y,
        label="blue_chest",
    )

    write_log(
        f"Clicking blue chest | "
        f"mouse_before=({mouse_before_x}, {mouse_before_y}) | "
        f"screenshot_local=({local_x}, {local_y}) | "
        f"client=({client_x}, {client_y}) | "
        f"screen=({screen_x}, {screen_y}) | "
        f"scaling_active={scaling_status.get('active')} | "
        f"window_rect={window_rect} | "
        f"client_origin={format_diag_value(client_origin)} | "
        f"blue_box=({blue_left},{blue_top})-({blue_right},{blue_bottom}) | "
        f"confidence={best_blue['confidence']:.2f}"
    )

    return open_queued_chests(hwnd, local_x, local_y, "blue")

def print_bot_status_on_change(bot_info):
    """
    Print bot status only when important state values change.
    Ignores countdown/message changes to avoid freeze spam.
    """
    if not state_memory.should_print_bot_status(bot_info):
        return

    safe_print(
        "\n"
        f"Bot state: {bot_info['state']} | "
        f"Boss: {bot_info['boss_visible']} | "
        f"Blue chest: {bot_info['blue_chest_visible']} | "
        f"Blue log: {bot_info['blue_log_visible']} | "
        f"{bot_info['message']}"
    )


def maybe_log_heartbeat(current_time, bot_info):
    if not state_memory.heartbeat_due(current_time, HEARTBEAT_LOG_INTERVAL_SECONDS):
        return

    route = get_current_route()
    _, max_trials, _ = get_no_chest_policy_for_current_route()

    write_log(
        "HEARTBEAT | "
        f"state={bot_info['state']} | "
        f"route={current_route_index + 1}/{len(ROUTE)} | "
        f"target={route['difficulty']} | {route['chapter']} | {route['level']} | "
        f"no_chest_count={state_memory.no_chest_trial_count}/{max_trials}"
    )


def find_mouse_rest_point(img):
    """Center of the HERO title in a screenshot, or None when it is not visible."""
    match = match_template(img, load_template(MOUSE_REST_TEMPLATE_PATH))

    if match["confidence"] < MOUSE_REST_MATCH_THRESHOLD:
        return None, match["confidence"]

    return match["center"], match["confidence"]


input_controller = InputController(
    write_log=write_log,
    capture_window=capture_window,
    safe_window_rect=safe_window_rect,
    safe_client_rect=safe_client_rect,
    safe_client_origin=safe_client_origin,
    format_diag_value=format_diag_value,
    get_config=get_config,
    get_game_hwnd=lambda: GAME_HWND,
    regions=REGIONS,
    nav_click_delay_seconds=NAV_CLICK_DELAY_SECONDS,
    map_scroll_chunk_repeat=MAP_SCROLL_CHUNK_REPEAT,
    fast_scroll_use_burst=FAST_SCROLL_USE_BURST,
    fast_scroll_burst_count=FAST_SCROLL_BURST_COUNT,
    coordinate_scaling_enabled=COORDINATE_SCALING_ENABLED,
    coordinate_scaling_auto_detect=COORDINATE_SCALING_AUTO_DETECT,
    coordinate_scaling_tolerance=COORDINATE_SCALING_TOLERANCE,
    pause_on_severe_coordinate_mismatch=PAUSE_ON_SEVERE_COORDINATE_MISMATCH,
    mouse_fail_safe_margin_px=MOUSE_FAIL_SAFE_MARGIN_PX,
    mouse_parking_enabled=MOUSE_PARKING_ENABLED,
    mouse_parking_x=MOUSE_PARKING_X,
    mouse_parking_y=MOUSE_PARKING_Y,
    mouse_parking_wait_seconds=MOUSE_PARKING_WAIT_SECONDS,
    mouse_parking_mode=MOUSE_PARKING_MODE,
    mouse_parking_static_x=MOUSE_PARKING_STATIC_X,
    mouse_parking_static_y=MOUSE_PARKING_STATIC_Y,
    mouse_parking_fail_safe_relocate_enabled=MOUSE_PARKING_FAIL_SAFE_RELOCATE_ENABLED,
    mouse_parking_fail_safe_min_screen_margin_px=MOUSE_PARKING_FAIL_SAFE_MIN_SCREEN_MARGIN_PX,
    mouse_parking_fallback_static_x=MOUSE_PARKING_FALLBACK_STATIC_X,
    mouse_parking_fallback_static_y=MOUSE_PARKING_FALLBACK_STATIC_Y,
    find_rest_point_in_image=find_mouse_rest_point,
)

# Preserve the old helper names in runner while the implementations live in actions.py.
local_to_client = input_controller.local_to_client
update_coordinate_scaling_status = input_controller.update_coordinate_scaling_status
log_coordinate_scaling_status = input_controller.log_coordinate_scaling_status
screenshot_local_to_click_coordinates = input_controller.screenshot_local_to_click_coordinates
park_mouse_before_recognition = input_controller.park_mouse_before_recognition
get_mouse_position = input_controller.position
get_screen_size = input_controller.screen_size

def legacy_static_map_scroll_focus():
    x1, y1, x2, y2 = REGIONS["map_panel"]
    map_w = x2 - x1
    map_h = y2 - y1
    return int(x1 + 0.65 * map_w), int(y1 + 0.50 * map_h)


def clamp_point_to_image(point, img, margin):
    if img is None:
        return point

    height, width = img.shape[:2]

    if width <= 0 or height <= 0:
        return point

    max_x = max(margin, width - margin - 1)
    max_y = max(margin, height - margin - 1)
    x = min(max(int(point[0]), margin), max_x)
    y = min(max(int(point[1]), margin), max_y)
    return x, y


def build_dynamic_scroll_focus_from_level(img, route):
    if route is None:
        return None

    try:
        template = load_template(route["level_template"])
    except Exception:
        template = None

    if template is None:
        return None

    map_img = crop(img, REGIONS["map_panel"])

    if map_img is None:
        return None

    match = match_template(map_img, template)
    confidence = match["confidence"]

    if confidence < DYNAMIC_SCROLL_FOCUS_MIN_ANCHOR_CONFIDENCE:
        return None

    map_x1, _, _, _ = clamp_region(img, REGIONS["map_panel"])
    center_x, _center_y = match["center"]
    return {
        "point": (map_x1 + center_x, DYNAMIC_SCROLL_FOCUS_Y),
        "source": "visible_level_template",
        "confidence": confidence,
        "coordinate_space": "screenshot",
    }


def choose_map_scroll_focus(hwnd, route=None):
    fallback_x, fallback_y = legacy_static_map_scroll_focus()
    fallback = {
        "point": (fallback_x, fallback_y),
        "source": "static_map_panel",
        "confidence": None,
        "coordinate_space": "legacy_local",
    }

    if not DYNAMIC_SCROLL_FOCUS_ENABLED:
        write_log(
            f"Dynamic scroll focus fallback | reason=disabled | "
            f"selected_local=({fallback_x}, {fallback_y}) | source=static_map_panel"
        )
        return fallback

    try:
        img = capture_window(hwnd)
    except Exception as e:
        write_log(f"Dynamic scroll focus unavailable | reason=capture_failed | error={e}")
        write_log(
            f"Dynamic scroll focus fallback | reason=capture_failed | "
            f"selected_local=({fallback_x}, {fallback_y}) | source=static_map_panel"
        )
        return fallback

    selected = None

    try:
        _difficulty_name, anchor_center, anchor_confidence, _ = find_best_difficulty_anchor(img)

        if anchor_center is not None and anchor_confidence >= DYNAMIC_SCROLL_FOCUS_MIN_ANCHOR_CONFIDENCE:
            selected = {
                "point": (anchor_center[0], DYNAMIC_SCROLL_FOCUS_Y),
                "source": "difficulty_anchor",
                "confidence": anchor_confidence,
                "coordinate_space": "screenshot",
            }
    except Exception as e:
        write_log(f"Dynamic scroll focus unavailable | source=difficulty_anchor | error={e}")

    if selected is None:
        try:
            chapter_candidates = [
                item
                for item in collect_chapter_tab_candidates(img)
                if item.get("confidence", 0.0) >= DYNAMIC_SCROLL_FOCUS_MIN_ANCHOR_CONFIDENCE
            ]

            if chapter_candidates:
                avg_x = int(round(sum(item["center"][0] for item in chapter_candidates) / len(chapter_candidates)))
                selected = {
                    "point": (avg_x, DYNAMIC_SCROLL_FOCUS_Y),
                    "source": "chapter_tab_geometry",
                    "confidence": max(item["confidence"] for item in chapter_candidates),
                    "coordinate_space": "screenshot",
                }
        except Exception as e:
            write_log(f"Dynamic scroll focus unavailable | source=chapter_tab_geometry | error={e}")

    if selected is None:
        selected = build_dynamic_scroll_focus_from_level(img, route)

    if selected is None:
        write_log(
            f"Dynamic scroll focus fallback | reason=no_dynamic_anchor | "
            f"selected_local=({fallback_x}, {fallback_y}) | source=static_map_panel"
        )
        return fallback

    margin = DYNAMIC_SCROLL_FOCUS_EDGE_MARGIN_PX
    unclamped = selected["point"]
    selected["point"] = clamp_point_to_image(selected["point"], img, margin)

    if selected["point"] != unclamped:
        write_log(
            f"Dynamic scroll focus fallback | reason=clamped_away_from_edge | "
            f"source={selected['source']} | original_local={unclamped} | "
            f"selected_local={selected['point']} | edge_margin={margin}"
        )

    return selected


def resolve_map_scroll_focus(hwnd, route=None, label="scroll"):
    focus = choose_map_scroll_focus(hwnd, route=route)
    local_x, local_y = focus["point"]
    coordinate_space = focus.get("coordinate_space", "legacy_local")

    if coordinate_space == "screenshot":
        client_x, client_y, screen_x, screen_y, scaling_status = screenshot_local_to_click_coordinates(
            hwnd,
            local_x,
            local_y,
            label=label,
        )
    else:
        client_x, client_y, screen_x, screen_y = local_to_client(hwnd, local_x, local_y)
        scaling_status = {"active": False, "reason": f"{coordinate_space}_coordinate_space"}

    write_log(
        f"Dynamic scroll focus selected | "
        f"source={focus.get('source')} | "
        f"anchor_confidence={format_diag_value(focus.get('confidence'))} | "
        f"selected_local=({local_x}, {local_y}) | "
        f"selected_screen=({screen_x}, {screen_y}) | "
        f"coordinate_space={coordinate_space} | "
        f"scaling_active={scaling_status.get('active')}"
    )

    return {
        "local_x": local_x,
        "local_y": local_y,
        "client_x": client_x,
        "client_y": client_y,
        "screen_x": screen_x,
        "screen_y": screen_y,
        "coordinate_space": coordinate_space,
        "source": focus.get("source"),
        "scaling_active": scaling_status.get("active"),
    }


def resolve_legacy_map_scroll_focus(hwnd, reason, label="scroll"):
    local_x, local_y = legacy_static_map_scroll_focus()
    client_x, client_y, screen_x, screen_y = local_to_client(hwnd, local_x, local_y)

    write_log(
        f"Dynamic scroll focus fallback | reason={reason} | "
        f"selected_local=({local_x}, {local_y}) | "
        f"selected_screen=({screen_x}, {screen_y}) | source=static_map_panel"
    )

    return {
        "local_x": local_x,
        "local_y": local_y,
        "client_x": client_x,
        "client_y": client_y,
        "screen_x": screen_x,
        "screen_y": screen_y,
        "coordinate_space": "legacy_local",
        "source": "static_map_panel",
        "scaling_active": False,
    }


def click_window_point(
    hwnd,
    local_x,
    local_y,
    label="",
    coordinate_space="screenshot",
    button="left",
    settle_seconds=None,
):
    return input_controller.click_window_point(
        hwnd,
        local_x,
        local_y,
        label=label,
        coordinate_space=coordinate_space,
        button=button,
        settle_seconds=settle_seconds,
    )


def wait_for_screen(condition, timeout, interval=0.1):
    """
    Capture the game until condition(screenshot) is true or the timeout passes.
    Returns (condition_met, last_screenshot).
    """
    started = time.time()

    while True:
        screenshot = capture_window(GAME_HWND)

        if screenshot is not None and condition(screenshot):
            return True, screenshot

        if time.time() - started >= timeout:
            return False, screenshot

        time.sleep(interval)
    
def scroll_map(hwnd, direction, repeat=None, route=None):
    """
    Scroll inside the map panel from a dynamic safe point.

    direction: 'up' or 'down'
    repeat: number of wheel scroll pulses
    """
    if repeat is None:
        repeat = MAP_SCROLL_CHUNK_REPEAT

    focus = resolve_map_scroll_focus(
        hwnd,
        route=route,
        label=f"scroll_map_{direction}",
    )
    return input_controller.scroll_map(
        hwnd,
        direction,
        repeat,
        focus,
        resolve_legacy_focus=lambda reason, label: resolve_legacy_map_scroll_focus(
            hwnd,
            reason=reason,
            label=label,
        ),
    )


def fast_scroll_map_boundary(hwnd, direction, repeat, route=None):
    return input_controller.fast_scroll_map_boundary(
        hwnd,
        direction,
        repeat,
        focus_factory=lambda: resolve_map_scroll_focus(
            hwnd,
            route=route,
            label=f"fast_scroll_{direction}",
        ),
        resolve_legacy_focus=lambda reason, label: resolve_legacy_map_scroll_focus(
            hwnd,
            reason=reason,
            label=label,
        ),
        slow_scroll_fallback=lambda fallback_repeat: scroll_map(
            hwnd,
            direction,
            repeat=fallback_repeat,
        ),
    )


def click_or_verify_level_dot(hwnd, match_info, route):
    """
    Verify target level selection using green dot.
    If not already selected, find white dot, click it, then verify green dot.
    """
    white_template = load_template(LEVEL_DOT_WHITE_TEMPLATE)
    green_template = load_template(LEVEL_DOT_GREEN_TEMPLATE)

    if white_template is None:
        write_log(f"NAV FAILED: could not load white dot template: {LEVEL_DOT_WHITE_TEMPLATE}")
        return False

    if green_template is None:
        write_log(f"NAV FAILED: could not load green dot template: {LEVEL_DOT_GREEN_TEMPLATE}")
        return False

    img = capture_window(hwnd)

    green_found, green_center, green_conf = find_level_dot_left_of_text(
        img,
        match_info,
        green_template,
        LEVEL_DOT_GREEN_MATCH_THRESHOLD,
        dot_name="green"
    )

    if green_found:
        write_log(
            f"NAV verified: level already selected | "
            f"route={route['level']} | green_dot={green_center} | confidence={green_conf:.2f}"
        )
        state_memory.mark_level_selection_evidence(
            route,
            "green_dot_already_selected",
            green_center,
            green_conf,
        )
        return True

    white_found, white_center, white_conf = find_level_dot_left_of_text(
        img,
        match_info,
        white_template,
        LEVEL_DOT_WHITE_MATCH_THRESHOLD,
        dot_name="white"
    )

    if not white_found:
        write_log(
            f"NAV DOT FAILED: neither green nor white dot found for level {route['level']} | "
            f"green_conf={green_conf:.2f} | white_conf={white_conf:.2f}"
        )
        return False

    write_log(
        f"Found selectable white dot | "
        f"route={route['level']} | dot_center={white_center} | confidence={white_conf:.2f}"
    )

    if ENABLE_ROUTE_NAVIGATION:
        click_ok = click_window_point(
            hwnd,
            white_center[0],
            white_center[1],
            label=f"level_dot_{route['level']}",
        )

        if not click_ok:
            write_log(
                f"NAV DOT FAILED: click failed safely | route={route['level']} | "
                f"dot_center={white_center}"
            )
            return False

        time.sleep(0.8)

        img_after = capture_window(hwnd)

        green_found_after, green_center_after, green_conf_after = find_level_dot_left_of_text(
            img_after,
            match_info,
            green_template,
            LEVEL_DOT_GREEN_MATCH_THRESHOLD,
            dot_name="green_after_click"
        )

        if green_found_after:
            write_log(
                f"NAV verified after click: level selected | "
                f"route={route['level']} | green_dot={green_center_after} | confidence={green_conf_after:.2f}"
            )
            state_memory.mark_level_selection_evidence(
                route,
                "green_dot_after_click",
                green_center_after,
                green_conf_after,
            )
            return True

        write_log(
            f"NAV WARNING: clicked white dot but green verification failed | "
            f"route={route['level']} | green_conf_after={green_conf_after:.2f}"
        )
        save_visual_debug_artifacts(
            img_after,
            reason=f"selected_level_verification_failed:{route['level']}",
            roi=REGIONS["map_panel"],
            target_name=LEVEL_DOT_GREEN_TEMPLATE,
            confidence=green_conf_after,
            threshold=LEVEL_DOT_GREEN_MATCH_THRESHOLD,
        )
        return False

    else:
        write_log(
            f"DRY RUN NAV: would click white dot for level {route['level']} "
            f"at local={white_center}"
        )
        return True

def try_current_visible_level(hwnd, route, level_template, threshold, context):
    """
    Check the current map view before scrolling.
    Returns True/False when the target is visible, None when not visible.
    """
    if MOUSE_PARKING_BEFORE_LEVEL_DETECTION:
        park_mouse_before_recognition(
            f"level_detection:{route['level']}:{context}",
            hwnd,
        )
    img = capture_window(hwnd)

    found, match_info, confidence = detect_level_in_map(
        img,
        level_template,
        threshold=threshold,
        route=route,
        context=context,
    )

    if (
        not found
        and context == "before_scroll"
        and threshold - confidence <= LEVEL_NEAR_MATCH_MARGIN
    ):
        write_log(
            f"NAV near level match; retrying current view before scroll | "
            f"route={route['level']} | confidence={confidence:.2f} | "
            f"threshold={threshold:.2f} | margin={LEVEL_NEAR_MATCH_MARGIN:.2f}"
        )
        time.sleep(0.5)
        if MOUSE_PARKING_BEFORE_LEVEL_DETECTION:
            park_mouse_before_recognition(
                f"level_detection:{route['level']}:{context}_retry",
                hwnd,
            )
        img = capture_window(hwnd)
        found, match_info, confidence = detect_level_in_map(
            img,
            level_template,
            threshold=threshold,
            route=route,
            context=f"{context}_retry",
        )

    if not found:
        if (
            LEVEL_CAUTIOUS_ACCEPT_THRESHOLD is not None
            and confidence >= LEVEL_CAUTIOUS_ACCEPT_THRESHOLD
        ):
            write_log(
                f"NAV cautious level candidate detected | "
                f"route={route['level']} | context={context} | "
                f"confidence={confidence:.2f} | "
                f"cautious_threshold={LEVEL_CAUTIOUS_ACCEPT_THRESHOLD:.2f} | "
                f"strong_threshold={threshold:.2f} | "
                "not accepting direct execution without verification"
            )

        if (
            context == "before_scroll"
            and match_info is not None
            and threshold - confidence <= LEVEL_NEAR_MATCH_MARGIN
            and level_match_passes_expected_y(route, match_info, context)
            and verify_current_level_selected_by_green_text(
                img,
                match_info,
                route,
                confidence,
                threshold
            )
        ):
            return True

        write_log(
            f"NAV current view: level not visible | "
            f"route={route['level']} | context={context} | "
            f"best_confidence={confidence:.2f} | threshold={threshold:.2f}"
        )
        return None

    if not level_match_passes_expected_y(route, match_info, context):
        return None

    write_log(
        f"NAV found level {route['level']} on current view | "
        f"context={context} | confidence={confidence:.2f} | "
        f"threshold={threshold:.2f} | center={match_info['center_full']} | "
        f"box={match_info['top_left_full']}-{match_info['bottom_right_full']}"
    )

    return click_or_verify_level_dot(hwnd, match_info, route)


def get_current_route():
    return state_memory.get_current_route(ROUTE, current_route_index)


def clear_active_same_tier_substitute(reason):
    state_memory.clear_active_same_tier_substitute(reason, write_log=write_log)


def set_active_same_tier_substitute(route, original_route, reason):
    state_memory.set_active_same_tier_substitute(
        route,
        original_route,
        reason,
        write_log=write_log,
    )


def get_route_navigation_key(route=None):
    if route is None:
        route = get_current_route()

    return state_memory.get_route_navigation_key(current_route_index, route)


def detect_same_tier_unavailable_difficulty(original_route, failure_reason, observed, original_tier):
    target_difficulty = original_route.get("difficulty")
    observed_difficulty = (observed or {}).get("difficulty")
    observed_confidence = float((observed or {}).get("difficulty_confidence") or 0.0)

    if not target_difficulty:
        return None

    reason_text = str(failure_reason or "")
    difficulty_related = (
        "difficulty" in reason_text
        or reason_text.startswith("target_invariant_failed")
    )

    if not difficulty_related:
        return None

    if observed_difficulty == target_difficulty:
        return None

    write_log(
        f"Same-tier substitution unavailable difficulty detected | "
        f"original={route_target_label(original_route)} | "
        f"original_tier={original_tier} | "
        f"unavailable_difficulty={target_difficulty} | "
        f"observed_difficulty={observed_difficulty} | "
        f"observed_confidence={observed_confidence:.2f} | "
        f"failure_reason={failure_reason}"
    )
    return target_difficulty


def build_same_tier_substitution_candidates(original_route, unavailable_difficulty=None):
    original_tier = get_chest_tier_for_route(
        original_route.get("difficulty"),
        original_route.get("chapter"),
        original_route.get("level"),
    )

    if original_tier is None:
        return original_tier, [], []

    original_id = route_identity(original_route)
    seen = {original_id}
    candidates = []
    unavailable_skips = []

    def known_same_tier_routes():
        known = []

        for level in AVAILABLE_LEVELS:
            if not level.get("enabled", True):
                continue
            tier = get_chest_tier_for_route(
                level.get("difficulty"),
                level.get("chapter"),
                level.get("level"),
            )
            if tier == original_tier:
                known.append(level)

        return known

    def farm_plan_same_tier_routes():
        planned = []

        for route in ROUTE:
            tier = get_chest_tier_for_route(
                route.get("difficulty"),
                route.get("chapter"),
                route.get("level"),
            )
            if tier == original_tier:
                planned.append(route)

        return planned

    def add_candidate(route, reason, source):
        identity = route_identity(route)

        if identity in seen:
            return

        if unavailable_difficulty and route.get("difficulty") == unavailable_difficulty:
            skipped = {
                "candidate": identity,
                "candidate_tier": original_tier,
                "priority_reason": reason,
                "unavailable_difficulty": unavailable_difficulty,
            }
            unavailable_skips.append(skipped)
            seen.add(identity)
            write_log(
                f"Same-tier substitution candidate skipped due to unavailable difficulty | "
                f"original={route_target_label(original_route)} | "
                f"original_tier={original_tier} | "
                f"unavailable_difficulty={unavailable_difficulty} | "
                f"candidate={route_target_label(route)} | "
                f"candidate_tier={original_tier} | "
                f"priority_reason={reason}"
            )
            return

        if not SAME_TIER_SUBSTITUTION_ALLOW_CROSS_DIFFICULTY and route.get("difficulty") != original_route.get("difficulty"):
            return

        seen.add(identity)
        candidates.append({
            "route": same_tier_route_copy(route, original_route, source),
            "reason": reason,
            "tier": original_tier,
        })

    known_routes = known_same_tier_routes()

    same_chapter = [
        route for route in known_routes
        if route.get("difficulty") == original_route.get("difficulty")
        and route.get("chapter") == original_route.get("chapter")
    ]
    for route in sorted(same_chapter, key=lambda item: same_tier_priority_sort_key(item, original_route)):
        add_candidate(route, "same_difficulty_same_chapter_nearest_level", "available_levels")

    same_difficulty_other_chapter = [
        route for route in known_routes
        if route.get("difficulty") == original_route.get("difficulty")
        and route.get("chapter") != original_route.get("chapter")
    ]
    for route in sorted(same_difficulty_other_chapter, key=lambda item: same_tier_priority_sort_key(item, original_route)):
        add_candidate(route, "same_difficulty_other_chapter", "available_levels")

    if SAME_TIER_SUBSTITUTION_PREFER_FARM_PLAN_ROUTES:
        for route in farm_plan_same_tier_routes():
            add_candidate(route, "farm_plan_same_tier", "farm_plan")

    for route in sorted(known_routes, key=lambda item: same_tier_priority_sort_key(item, original_route)):
        if route.get("difficulty") != original_route.get("difficulty"):
            reason = "cross_difficulty_same_tier"
        else:
            reason = "other_known_same_tier"
        add_candidate(route, reason, "available_levels")

    return original_tier, candidates[:SAME_TIER_SUBSTITUTION_MAX_CANDIDATES], unavailable_skips


def navigate_to_candidate_route_with_recovery(candidate_route, context):
    selected = select_difficulty_and_chapter(GAME_HWND, candidate_route)

    if not selected:
        write_log(
            f"Same-tier substitution candidate difficulty/chapter selection failed | "
            f"context={context} | candidate={route_target_label(candidate_route)}"
        )
        recovered = recover_navigation_hierarchy(
            GAME_HWND,
            candidate_route,
            reason=f"same_tier_substitution_{context}_difficulty_or_chapter_failed",
        )

        if recovered == RECOVERY_REWARD_HANDLED:
            consume_reward_navigation_interruption("same_tier_substitution")
            return True, {"reward_handled": True}

        if not recovered:
            _, observed = check_route_target_invariant(
                GAME_HWND,
                candidate_route,
                f"same_tier_substitution_{context}_recovery_failed",
            )
            return False, observed

    level_ok = find_and_click_level_by_template(GAME_HWND, candidate_route)

    if not level_ok:
        write_log(
            f"Same-tier substitution candidate level selection failed; starting recovery | "
            f"context={context} | candidate={route_target_label(candidate_route)}"
        )
        level_ok = recover_navigation_hierarchy(
            GAME_HWND,
            candidate_route,
            reason=f"same_tier_substitution_{context}_level_failed",
        )

    if level_ok == RECOVERY_REWARD_HANDLED:
        consume_reward_navigation_interruption("same_tier_substitution")
        return True, {"reward_handled": True}

    if not level_ok:
        _, observed = check_route_target_invariant(
            GAME_HWND,
            candidate_route,
            f"same_tier_substitution_{context}_level_recovery_failed",
        )
        return False, observed

    invariant_ok, observed = check_route_target_invariant(
        GAME_HWND,
        candidate_route,
        f"same_tier_substitution_{context}_final_invariant",
    )
    return invariant_ok, observed


def try_same_tier_substitution_before_skip(original_route, failure_reason, observed):
    if not SAME_TIER_SUBSTITUTION_ENABLED:
        write_log(
            f"Same-tier substitution disabled | "
            f"original={route_target_label(original_route)} | reason={failure_reason}"
        )
        observed["same_tier_substitution"] = {"status": "disabled"}
        return False

    original_tier = get_chest_tier_for_route(
        original_route.get("difficulty"),
        original_route.get("chapter"),
        original_route.get("level"),
    )
    unavailable_difficulty = detect_same_tier_unavailable_difficulty(
        original_route,
        failure_reason,
        observed,
        original_tier,
    )
    original_tier, candidates, unavailable_skips = build_same_tier_substitution_candidates(
        original_route,
        unavailable_difficulty=unavailable_difficulty,
    )
    observed["same_tier_substitution"] = {
        "status": "started",
        "original_tier": original_tier,
        "candidate_count": len(candidates),
        "unavailable_difficulty": unavailable_difficulty,
        "unavailable_difficulty_skipped_count": len(unavailable_skips),
    }

    write_log(
        f"Same-tier substitution start | "
        f"original={route_target_label(original_route)} | "
        f"original_tier={original_tier} | reason={failure_reason} | "
        f"max_candidates={SAME_TIER_SUBSTITUTION_MAX_CANDIDATES} | "
        f"unavailable_difficulty={unavailable_difficulty}"
    )

    if original_tier is None or not candidates:
        if unavailable_difficulty and unavailable_skips:
            write_log(
                f"Same-tier substitution skipped; no candidates after unavailable difficulty filter | "
                f"original={route_target_label(original_route)} | "
                f"original_tier={original_tier} | "
                f"unavailable_difficulty={unavailable_difficulty} | "
                f"skipped_candidates={len(unavailable_skips)}"
            )

        write_log(
            f"Same-tier substitution exhausted | "
            f"original={route_target_label(original_route)} | "
            f"original_tier={original_tier} | reason=no_known_same_tier_candidate"
        )
        observed["same_tier_substitution"]["status"] = (
            "no_candidate_after_unavailable_difficulty_filter"
            if unavailable_difficulty and unavailable_skips
            else "no_candidate"
        )
        observed["same_tier_substitution"]["unavailable_difficulty_skips"] = unavailable_skips
        return False

    failed_candidates = []

    for attempt_index, entry in enumerate(candidates, start=1):
        candidate = entry["route"]
        candidate_tier = entry["tier"]
        priority_reason = entry["reason"]

        write_log(
            f"Same-tier substitution candidate | "
            f"attempt={attempt_index}/{len(candidates)} | "
            f"original={route_target_label(original_route)} | "
            f"original_tier={original_tier} | "
            f"candidate={route_target_label(candidate)} | "
            f"candidate_tier={candidate_tier} | "
            f"priority_reason={priority_reason}"
        )

        ok, candidate_observed = navigate_to_candidate_route_with_recovery(
            candidate,
            f"attempt_{attempt_index}",
        )

        if ok:
            if isinstance(candidate_observed, dict) and candidate_observed.get("reward_handled"):
                write_log(
                    f"Same-tier substitution stopped by reward priority | "
                    f"attempt={attempt_index}/{len(candidates)} | "
                    f"candidate={route_target_label(candidate)}"
                )
                observed["same_tier_substitution"] = {
                    "status": "reward_handled",
                    "original_tier": original_tier,
                    "candidate": route_identity(candidate),
                    "attempt": attempt_index,
                }
                return True

            set_active_same_tier_substitute(
                candidate,
                original_route,
                f"same_tier_substitution_attempt_{attempt_index}",
            )
            reset_consecutive_navigation_skips("same_tier_substitution_success")
            reset_route_navigation_retries("same_tier_substitution_success")
            reset_no_chest_trial_count("same_tier_substitution_success")
            reset_route_detection_memory()
            write_log(
                f"Same-tier substitution succeeded | "
                f"attempt={attempt_index}/{len(candidates)} | "
                f"original={route_target_label(original_route)} | "
                f"original_tier={original_tier} | "
                f"candidate={route_target_label(candidate)} | "
                f"candidate_tier={candidate_tier} | "
                f"priority_reason={priority_reason}"
            )
            observed["same_tier_substitution"] = {
                "status": "succeeded",
                "original_tier": original_tier,
                "unavailable_difficulty": unavailable_difficulty,
                "candidate": route_identity(candidate),
                "candidate_tier": candidate_tier,
                "priority_reason": priority_reason,
                "attempt": attempt_index,
                "unavailable_difficulty_skipped_count": len(unavailable_skips),
            }
            return True

        failed_candidates.append({
            "candidate": route_identity(candidate),
            "candidate_tier": candidate_tier,
            "priority_reason": priority_reason,
            "observed": candidate_observed,
        })
        write_log(
            f"Same-tier substitution failed | "
            f"attempt={attempt_index}/{len(candidates)} | "
            f"candidate={route_target_label(candidate)} | "
            f"candidate_tier={candidate_tier} | "
            f"priority_reason={priority_reason}"
        )

    write_log(
        f"Same-tier substitution exhausted | "
        f"original={route_target_label(original_route)} | "
        f"original_tier={original_tier} | attempts={len(candidates)}"
    )
    observed["same_tier_substitution"] = {
        "status": "exhausted",
        "original_tier": original_tier,
        "unavailable_difficulty": unavailable_difficulty,
        "unavailable_difficulty_skips": unavailable_skips,
        "failed_candidates": failed_candidates,
    }
    return False


def reset_consecutive_navigation_skips(reason):
    state_memory.reset_consecutive_navigation_skips(reason, write_log=write_log)


def observe_route_target_state(hwnd, route):
    try:
        park_mouse_before_recognition(
            f"route_target_invariant:{route.get('level')}",
            hwnd,
            enabled=(
                MOUSE_PARKING_BEFORE_CHAPTER_DETECTION
                or MOUSE_PARKING_BEFORE_DIFFICULTY_DETECTION
                or MOUSE_PARKING_BEFORE_LEVEL_DETECTION
            ),
        )
        img = capture_window(hwnd)
    except Exception as e:
        observed = empty_route_target_observation()
        observed["error"] = str(e)
        return observed

    return observe_route_target_state_from_image(img, route)


def check_route_target_invariant(hwnd, route, reason):
    observed = observe_route_target_state(hwnd, route)

    write_log(
        f"Route target invariant check | reason={reason} | "
        f"target={route_target_label(route)} | "
        f"observed_difficulty={observed.get('difficulty')}:{observed.get('difficulty_confidence', 0.0):.2f} | "
        f"observed_chapter={observed.get('chapter')}:{observed.get('chapter_confidence', 0.0):.2f} | "
        f"level_match={observed.get('level_match_found')}:{observed.get('level_confidence', 0.0):.2f} | "
        f"level_selected={observed.get('level_selected')} | "
        f"level_strict_selected={observed.get('level_strict_selected')} | "
        f"selected_evidence={observed.get('level_selected_evidence_passed')} | "
        f"level_center={observed.get('level_center')}"
    )

    invariant_passed = route_target_invariant_passes(route, observed)

    if not invariant_passed:
        evidence = state_memory.last_route_level_selection_evidence

        if isinstance(evidence, dict):
            evidence_route_identity = evidence.get("route_identity")
            target_route_identity = (
                route.get("difficulty"),
                route.get("chapter"),
                route.get("level"),
            )
            evidence_timestamp = evidence.get("timestamp") or 0.0
            evidence_age = time.time() - evidence_timestamp
            evidence_green_confidence = evidence.get("green_confidence", 0.0) or 0.0
            level_confidence = observed.get("level_confidence", 0.0) or 0.0

            recent_evidence_ok = (
                evidence_route_identity == target_route_identity
                and evidence_age <= 10.0
                and evidence_green_confidence >= LEVEL_DOT_GREEN_MATCH_THRESHOLD
            )

            current_identity_ok = (
                route_target_identity_matches(route, observed)
                and route_target_invariant_confidence_is_strong(observed)
            )

            # A pressed stage's label turns green and the map may scroll, so the white
            # label template can't be relied on; read the green stage itself as well.
            relaxed_level_ok = (
                observed.get("level_y_ok")
                and level_confidence >= 0.75
            ) or current_stage_in_view(capture_window(hwnd), route["chapter"]) == route["level"]

            if recent_evidence_ok and current_identity_ok and relaxed_level_ok:
                observed["level_selected"] = True
                observed["level_selected_by_recent_click_evidence"] = True
                observed["recent_level_selection_evidence"] = {
                    "source": evidence.get("source"),
                    "age": evidence_age,
                    "green_confidence": evidence_green_confidence,
                    "green_center": evidence.get("green_center"),
                }
                invariant_passed = True
                write_log(
                    f"Route target invariant accepted by recent level-click evidence | "
                    f"reason={reason} | target={route_target_label(route)} | "
                    f"evidence_source={evidence.get('source')} | "
                    f"evidence_age={evidence_age:.2f}s | "
                    f"evidence_green_confidence={evidence_green_confidence:.3f} | "
                    f"level_confidence={level_confidence:.3f} | "
                    f"level_y_ok={observed.get('level_y_ok')}"
                )

    if (
        invariant_passed
        and observed.get("level_selected_evidence_passed")
        and not observed.get("level_strict_selected")
    ):
        write_log(
            "Route target invariant accepted by selected-level evidence | "
            f"reason={reason} | target={route_target_label(route)} | "
            f"level_confidence={observed.get('level_confidence', 0.0):.3f} | "
            f"route_threshold={observed.get('level_route_threshold', 0.0):.3f} | "
            f"invariant_floor={ROUTE_INVARIANT_LEVEL_CONFIDENCE_FLOOR:.3f} | "
            f"green_text_selected={observed.get('green_text_selected')} | "
            f"green_dot_selected={observed.get('green_dot_selected')} | "
            f"green_dot_confidence={observed.get('green_dot_confidence', 0.0):.3f} | "
            f"green_dot_min_confidence={ROUTE_INVARIANT_GREEN_DOT_MIN_CONFIDENCE:.3f} | "
            f"level_y_ok={observed.get('level_y_ok')}"
        )

    if invariant_passed and not route_target_invariant_confidence_is_strong(observed):
        write_log(
            f"Route target invariant confidence warning | reason={reason} | "
            f"target={route_target_label(route)} | "
            f"difficulty={observed.get('difficulty')}:{observed.get('difficulty_confidence', 0.0):.2f} "
            f"threshold={DIFFICULTY_MATCH_THRESHOLD:.2f} | "
            f"chapter={observed.get('chapter')}:{observed.get('chapter_confidence', 0.0):.2f} "
            f"threshold={CHAPTER_MATCH_THRESHOLD:.2f} | "
            f"level_match_found={observed.get('level_match_found')} | "
            f"level_y_ok={observed.get('level_y_ok')} | "
            f"green_text_selected={observed.get('green_text_selected')} | "
            f"green_dot_selected={observed.get('green_dot_selected')}"
        )
        write_log(
            f"Route target invariant accepted by identity + level verification | "
            f"reason={reason} | target={route_target_label(route)}"
        )

    if invariant_passed:
        write_log(
            f"Route target invariant passed | reason={reason} | "
            f"target={route_target_label(route)}"
        )
        return True, observed

    write_log(
        f"Route target invariant failed | reason={reason} | "
        f"target={route_target_label(route)} | observed={observed}"
    )
    return False, observed


def write_navigation_failure_report(route_index, route, observed, failure_reason, action_taken):
    try:
        debug_dir = get_debug_dir()
        debug_dir.mkdir(parents=True, exist_ok=True)
        report_path = debug_dir / "navigation_failures.jsonl"
        payload = {
            "timestamp": now_str(),
            "route_index": route_index + 1,
            "route_count": len(ROUTE),
            "target": {
                "difficulty": route.get("difficulty"),
                "chapter": route.get("chapter"),
                "level": route.get("level"),
                "name": route.get("name"),
            },
            "observed": observed,
            "failure_reason": failure_reason,
            "action_taken": action_taken,
        }

        with report_path.open("a", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
            f.write("\n")

        write_log(f"Navigation failure report written | path={report_path}")
    except Exception as e:
        write_log(f"Navigation failure report write failed | error={e}")


def mark_reward_navigation_interruption(context):
    state_memory.mark_reward_navigation_interruption(
        context,
        get_route_navigation_key(),
    )


def consume_reward_navigation_interruption(expected_context):
    return state_memory.consume_reward_navigation_interruption(
        expected_context,
        write_log=write_log,
    )


def clear_stale_reward_navigation_interruption(context):
    state_memory.clear_stale_reward_navigation_interruption(
        context,
        write_log=write_log,
    )


def route_template_is_loadable(route):
    template_path = route.get("level_template")

    if not template_path:
        return False

    return check_template_loadable(template_path)["status"] == "ok"


def find_anchor_level(difficulty, chapter, exclude_level=None):
    chapter_number = chapter_number_from_key(chapter)

    if chapter_number is None:
        return None

    preferred_levels = [
        f"{chapter_number}-1",
        f"{chapter_number}-2",
    ]

    for preferred_level in preferred_levels:
        if preferred_level == exclude_level:
            continue

        for level in AVAILABLE_LEVELS:
            if (
                level.get("difficulty") == difficulty
                and level.get("chapter") == chapter
                and level.get("level") == preferred_level
                and level.get("enabled", True)
                and route_template_is_loadable(level)
            ):
                return level.copy()

    for level in AVAILABLE_LEVELS:
        if (
            level.get("difficulty") == difficulty
            and level.get("chapter") == chapter
            and level.get("level") != exclude_level
            and level.get("enabled", True)
            and route_template_is_loadable(level)
        ):
            return level.copy()

    return None


def ordered_recovery_difficulties():
    preferred = ["normal", "nightmare", "hell", "torment"]
    ordered = [item for item in preferred if item in DIFFICULTY_TEMPLATES]

    for difficulty in DIFFICULTY_TEMPLATES:
        if difficulty not in ordered:
            ordered.append(difficulty)

    return ordered


def ordered_recovery_chapters():
    preferred = ["chapter_1", "chapter_2", "chapter_3"]
    ordered = [item for item in preferred if item in CHAPTER_TEMPLATES]

    for chapter in sorted(CHAPTER_TEMPLATES):
        if chapter not in ordered:
            ordered.append(chapter)

    return ordered


def select_recovery_reset_difficulty(hwnd, route, context):
    for difficulty in ordered_recovery_difficulties():
        reward_result = check_reward_priority_during_recovery(
            hwnd,
            f"{context}:reset_difficulty:{difficulty}",
        )
        if reward_result == RECOVERY_REWARD_HANDLED:
            return RECOVERY_REWARD_HANDLED

        ok = select_difficulty(hwnd, difficulty, recovery_fallback=True)

        if ok:
            write_log(
                f"RECOVERY reset difficulty anchor selected | "
                f"context={context} | difficulty={difficulty}"
            )
            return difficulty

        write_log(
            f"RECOVERY root candidate unavailable | "
            f"context={context} | type=difficulty | candidate={difficulty}"
        )

    return None


def select_recovery_reset_chapter(hwnd, route, context):
    difficulty = route.get("difficulty")

    for chapter in ordered_recovery_chapters():
        reward_result = check_reward_priority_during_recovery(
            hwnd,
            f"{context}:reset_chapter:{chapter}",
        )
        if reward_result == RECOVERY_REWARD_HANDLED:
            return RECOVERY_REWARD_HANDLED

        anchor = find_anchor_level(difficulty, chapter)

        if anchor is None:
            write_log(
                f"RECOVERY root candidate unavailable | "
                f"context={context} | type=chapter_level_anchor | "
                f"candidate={chapter} | difficulty={difficulty}"
            )
            continue

        chapter_ok = select_chapter(hwnd, chapter, recovery_fallback=True)

        if not chapter_ok:
            write_log(
                f"RECOVERY root candidate unavailable | "
                f"context={context} | type=chapter | candidate={chapter}"
            )
            continue

        level_ok = find_and_click_level_by_template(hwnd, anchor)

        if not level_ok:
            write_log(
                f"RECOVERY root candidate unavailable | "
                f"context={context} | type=level_anchor | "
                f"candidate={anchor['level']} | chapter={chapter}"
            )
            continue

        write_log(
            f"RECOVERY reset chapter anchor selected | "
            f"context={context} | chapter={chapter} | level={anchor['level']}"
        )
        return anchor

    return None


def recover_root_reset(hwnd, route, context):
    write_log(
        f"RECOVERY root reset start | context={context} | "
        f"target={route['difficulty']} | {route['chapter']} | {route['level']}"
    )

    reward_result = check_reward_priority_during_recovery(hwnd, f"{context}:root_start")
    if reward_result == RECOVERY_REWARD_HANDLED:
        return RECOVERY_REWARD_HANDLED

    reset_anchor = None
    reset_difficulty = None

    for difficulty in ordered_recovery_difficulties():
        reward_result = check_reward_priority_during_recovery(
            hwnd,
            f"{context}:root_difficulty:{difficulty}",
        )
        if reward_result == RECOVERY_REWARD_HANDLED:
            return RECOVERY_REWARD_HANDLED

        difficulty_ok = select_difficulty(
            hwnd,
            difficulty,
            recovery_fallback=True,
        )

        if not difficulty_ok:
            write_log(
                f"RECOVERY root candidate unavailable | "
                f"context={context} | type=difficulty | candidate={difficulty}"
            )
            continue

        write_log(
            f"RECOVERY reset difficulty anchor selected | "
            f"context={context} | difficulty={difficulty}"
        )

        reset_route = dict(route)
        reset_route["difficulty"] = difficulty
        candidate_anchor = select_recovery_reset_chapter(
            hwnd,
            reset_route,
            context,
        )

        if candidate_anchor == RECOVERY_REWARD_HANDLED:
            return RECOVERY_REWARD_HANDLED

        if candidate_anchor is None:
            write_log(
                f"RECOVERY root candidate unavailable | "
                f"context={context} | type=difficulty_chapter_level_root | "
                f"candidate={difficulty}"
            )
            continue

        reset_difficulty = difficulty
        reset_anchor = candidate_anchor
        break

    if reset_anchor is None:
        write_log(
            f"RECOVERY root reset failed: no reset difficulty/chapter/level anchor available | "
            f"context={context}"
        )
        return False

    write_log(
        f"RECOVERY reset level anchor selected | "
        f"context={context} | difficulty={reset_anchor['difficulty']} | "
        f"chapter={reset_anchor['chapter']} | level={reset_anchor['level']}"
    )

    target_difficulty_ok = select_difficulty(
        hwnd,
        route["difficulty"],
        recovery_fallback=True,
    )

    if not target_difficulty_ok:
        write_log(
            f"RECOVERY root reset failed: target difficulty unavailable after reset | "
            f"context={context} | target={route['difficulty']} | "
            f"reset_difficulty={reset_difficulty}"
        )
        return False

    target_chapter_ok = select_chapter(
        hwnd,
        route["chapter"],
        recovery_fallback=True,
    )

    if not target_chapter_ok:
        write_log(
            f"RECOVERY root reset failed: target chapter unavailable after reset | "
            f"context={context} | target={route['chapter']}"
        )
        return False

    target_level_ok = find_and_click_level_by_template(hwnd, route)

    write_log(
        f"RECOVERY root reset complete | context={context} | "
        f"target={route['difficulty']} | {route['chapter']} | {route['level']} | "
        f"success={target_level_ok}"
    )

    return target_level_ok


def check_reward_priority_during_recovery(hwnd, context):
    try:
        img = capture_window(hwnd)
        blue_template = load_template("templates/general/chest_blue.png")
        brown_template = load_template("templates/general/chest_brown.png")
    except Exception as e:
        write_log(f"Recovery reward-priority check skipped | context={context} | reason={e}")
        return False

    detections = detect_all_chests(img, blue_template, brown_template)
    blue_detections = [d for d in detections if d["type"] == "blue"]

    if not blue_detections:
        return False

    blue_log_visible, blue_log_region, blue_log_pixels = detect_blue_log(img)
    best_blue_confidence = max(d["confidence"] for d in blue_detections)

    if not blue_log_visible:
        write_log(
            f"Recovery saw blue chest but reward confirmation is uncertain | "
            f"context={context} | blue_confidence={best_blue_confidence:.2f}"
        )
        return False

    write_log(
        f"Reward priority interrupts navigation recovery | "
        f"context={context} | blue_confidence={best_blue_confidence:.2f} | "
        f"log_region={blue_log_region} | blue_pixels={blue_log_pixels}"
    )
    mark_reward_navigation_interruption(context)
    handle_confirmed_blue_drop(
        detections,
        "reward_priority_during_navigation_recovery",
        f"context={context} | blue_confidence={best_blue_confidence:.2f} | "
        f"log_region={blue_log_region} | blue_pixels={blue_log_pixels}",
        allow_pre_boss=True
    )
    return RECOVERY_REWARD_HANDLED


def reset_route_navigation_retries(reason):
    state_memory.reset_route_navigation_retries(
        reason,
        get_route_navigation_key(),
        write_log=write_log,
    )


def record_route_navigation_failure(reason):
    """
    Count failed full navigation attempts for the current route.
    Returns True when another retry is allowed.
    """
    global bot_state

    route = get_current_route()
    route_key = get_route_navigation_key(route)
    retry_allowed = state_memory.record_route_navigation_failure(
        route,
        route_key,
        MAX_ROUTE_NAVIGATION_RETRIES,
        reason,
        write_log=write_log,
    )

    if retry_allowed:
        return True

    bot_state = STATE_NAVIGATION_FAILED
    log_navigation_failed_marker(reason)
    write_log(
        f"NAV FAILED final; stopping repeated scroll | "
        f"route={route['name']} | difficulty={route['difficulty']} | "
        f"chapter={route['chapter']} | level={route['level']} | "
        f"failed_attempts={state_memory.route_navigation_retry_count} | "
        f"max_retries={MAX_ROUTE_NAVIGATION_RETRIES}"
    )
    return False


def difficulty_dropdown_geometry_option_center(anchor_center, difficulty):
    if anchor_center is None:
        return None, None

    if difficulty not in DIFFICULTY_DROPDOWN_ORDER:
        return None, None

    if DIFFICULTY_DROPDOWN_ROW_SPACING_PX <= 0:
        return None, None

    row_index = DIFFICULTY_DROPDOWN_ORDER.index(difficulty)
    option_x = int(anchor_center[0] + DIFFICULTY_DROPDOWN_OPTION_X_OFFSET)
    option_y = int(
        anchor_center[1]
        + DIFFICULTY_DROPDOWN_FIRST_ROW_OFFSET_Y
        + row_index * DIFFICULTY_DROPDOWN_ROW_SPACING_PX
    )
    return (option_x, option_y), row_index


def difficulty_list_is_open(img, anchor_center):
    """The open option list is a black box under the dropdown; the map behind it never is."""
    x, y = anchor_center
    box = img[max(0, y + 18):y + 98, max(0, x - 70):x + 70]
    return box.size > 0 and float((box.max(axis=2) < 20).mean()) >= 0.4


def reset_chapter_ambiguous_attempt_scope(reason):
    global chapter_ambiguous_click_attempts
    global chapter_ambiguous_attempt_scope_id
    global chapter_geometry_click_attempts

    cleared = len(chapter_ambiguous_click_attempts)
    geometry_cleared = len(chapter_geometry_click_attempts)
    chapter_ambiguous_click_attempts = {}
    chapter_geometry_click_attempts = {}
    chapter_ambiguous_attempt_scope_id += 1
    write_log(
        f"Chapter ambiguous attempt scope reset | "
        f"reason={reason} | scope={chapter_ambiguous_attempt_scope_id} | "
        f"cleared={cleared} | geometry_cleared={geometry_cleared}"
    )


def get_chapter_ambiguous_click_key(chapter, center):
    if center is None:
        return chapter_ambiguous_attempt_scope_id, chapter, None

    return chapter_ambiguous_attempt_scope_id, chapter, int(center[0]), int(center[1])


def get_chapter_ambiguous_click_count(chapter, center):
    return chapter_ambiguous_click_attempts.get(
        get_chapter_ambiguous_click_key(chapter, center),
        0
    )


def record_chapter_ambiguous_click_attempt(chapter, center):
    key = get_chapter_ambiguous_click_key(chapter, center)
    chapter_ambiguous_click_attempts[key] = chapter_ambiguous_click_attempts.get(key, 0) + 1
    write_log(
        f"Chapter ambiguous attempt recorded | "
        f"target={chapter} | center={center} | "
        f"scope={chapter_ambiguous_attempt_scope_id} | "
        f"attempt={chapter_ambiguous_click_attempts[key]}/{CHAPTER_AMBIGUOUS_CLICK_MAX_ATTEMPTS}"
    )
    return chapter_ambiguous_click_attempts[key]


def clear_chapter_ambiguous_attempt(chapter, center, reason):
    key = get_chapter_ambiguous_click_key(chapter, center)

    if key in chapter_ambiguous_click_attempts:
        del chapter_ambiguous_click_attempts[key]
        write_log(
            f"Chapter ambiguous attempt cleared after verification | "
            f"target={chapter} | center={center} | "
            f"scope={chapter_ambiguous_attempt_scope_id} | reason={reason}"
        )


def clear_chapter_ambiguous_attempts_for_chapter(chapter, reason):
    matching_keys = [
        key
        for key in chapter_ambiguous_click_attempts
        if len(key) >= 2 and key[0] == chapter_ambiguous_attempt_scope_id and key[1] == chapter
    ]
    geometry_keys = [
        key
        for key in chapter_geometry_click_attempts
        if len(key) >= 2 and key[0] == chapter_ambiguous_attempt_scope_id and key[1] == chapter
    ]

    for key in matching_keys:
        del chapter_ambiguous_click_attempts[key]

    for key in geometry_keys:
        del chapter_geometry_click_attempts[key]

    if matching_keys or geometry_keys:
        write_log(
            f"Chapter ambiguous attempts cleared after verification | "
            f"target={chapter} | scope={chapter_ambiguous_attempt_scope_id} | "
            f"cleared={len(matching_keys)} | geometry_cleared={len(geometry_keys)} | "
            f"reason={reason}"
        )


def get_chapter_geometry_click_key(chapter, center):
    if center is None:
        return chapter_ambiguous_attempt_scope_id, chapter, None

    return chapter_ambiguous_attempt_scope_id, chapter, int(center[0]), int(center[1])


def try_geometry_chapter_click_and_verify(hwnd, chapter, center, geometry, reason):
    if not CHAPTER_GEOMETRY_FALLBACK_ENABLED:
        return False

    if center is None or geometry is None:
        return False

    if not point_inside_region(center, REGIONS["map_panel"]):
        write_log(
            f"Chapter geometry fallback candidate rejected | "
            f"target={chapter} | center={center} | reason=outside_map_panel | "
            f"source={geometry.get('source')}"
        )
        return False

    key = get_chapter_geometry_click_key(chapter, center)
    previous_attempts = chapter_geometry_click_attempts.get(key, 0)

    if previous_attempts >= 1:
        write_log(
            f"Chapter geometry click attempt blocked within current context | "
            f"target={chapter} | center={center} | scope={chapter_ambiguous_attempt_scope_id} | "
            f"attempts={previous_attempts}/1"
        )
        return False

    chapter_geometry_click_attempts[key] = previous_attempts + 1
    write_log(
        f"Chapter geometry click attempt | target={chapter} | center={center} | "
        f"attempt=1/1 | reason={reason} | source={geometry.get('source')} | "
        f"centers={geometry.get('centers')}"
    )

    click_ok = click_window_point(
        hwnd,
        center[0],
        center[1],
        label=f"chapter_geometry_{chapter}",
    )

    if not click_ok:
        write_log(
            f"Chapter geometry verification failed | "
            f"target={chapter} | reason=click_failed_safely | center={center}"
        )
        return False

    time.sleep(0.8)
    park_mouse_before_recognition(
        f"chapter_geometry_verify:{chapter}",
        hwnd,
        enabled=MOUSE_PARKING_BEFORE_CHAPTER_DETECTION,
        recovery_fallback=True,
    )
    img_after = capture_window(hwnd)
    verified_chapter, selected_center_after, selected_conf_after, _ = find_current_chapter(img_after)

    if verified_chapter == chapter and selected_conf_after >= CHAPTER_GEOMETRY_MIN_CONFIDENCE:
        write_log(
            f"Chapter geometry verification passed | target={chapter} | "
            f"verified={verified_chapter} | confidence={selected_conf_after:.2f} | "
            f"center={selected_center_after}"
        )
        clear_chapter_ambiguous_attempts_for_chapter(
            chapter,
            "chapter_geometry_click_verified",
        )
        return True

    write_log(
        f"Chapter geometry verification failed | target={chapter} | "
        f"verified={verified_chapter} | confidence={selected_conf_after:.2f} | "
        f"center={selected_center_after}"
    )
    return False


def try_ambiguous_chapter_click_and_verify(hwnd, chapter, center, confidence, candidate_info):
    if not CHAPTER_AMBIGUOUS_CLICK_VERIFY_ENABLED:
        write_log(
            f"Chapter candidate ambiguous; bounded click-and-verify disabled | "
            f"target={chapter}"
        )
        return False

    if center is None:
        write_log(
            f"Chapter candidate ambiguous; no target center available for click-and-verify | "
            f"target={chapter}"
        )
        return False

    if confidence < CHAPTER_AMBIGUOUS_MIN_CONFIDENCE:
        write_log(
            f"Chapter candidate ambiguous; confidence below click-and-verify minimum | "
            f"target={chapter} | confidence={confidence:.2f} | "
            f"minimum={CHAPTER_AMBIGUOUS_MIN_CONFIDENCE:.2f}"
        )
        return False

    previous_attempts = get_chapter_ambiguous_click_count(chapter, center)

    if previous_attempts >= CHAPTER_AMBIGUOUS_CLICK_MAX_ATTEMPTS:
        write_log(
            f"Chapter ambiguous attempt blocked within current context | "
            f"target={chapter} | center={center} | "
            f"scope={chapter_ambiguous_attempt_scope_id} | "
            f"attempts={previous_attempts}/{CHAPTER_AMBIGUOUS_CLICK_MAX_ATTEMPTS}"
        )
        return False

    best_chapter = candidate_info.get("best_chapter")
    best_score = candidate_info.get("best_score")
    second_chapter = candidate_info.get("second_chapter")
    second_score = candidate_info.get("second_score")

    write_log(
        f"Chapter candidate ambiguous; attempting bounded click-and-verify | "
        f"target={chapter} | center={center} | confidence={confidence:.2f} | "
        f"best={best_chapter}:{best_score:.2f} | "
        f"second={second_chapter}:{second_score:.2f}"
    )

    attempt = record_chapter_ambiguous_click_attempt(chapter, center)
    write_log(
        f"Chapter ambiguous click attempt | "
        f"target={chapter} | attempt={attempt}/{CHAPTER_AMBIGUOUS_CLICK_MAX_ATTEMPTS} | "
        f"center={center} | confidence={confidence:.2f}"
    )

    click_ok = click_window_point(hwnd, center[0], center[1], label=f"chapter_ambiguous_{chapter}")

    if not click_ok:
        write_log(
            f"Chapter ambiguous click verification failed | "
            f"target={chapter} | reason=click_failed_safely | center={center}"
        )
        return False

    time.sleep(0.8)

    park_mouse_before_recognition(
        f"chapter_ambiguous_verify:{chapter}",
        hwnd,
        enabled=MOUSE_PARKING_BEFORE_CHAPTER_DETECTION,
    )
    img_after = capture_window(hwnd)
    verified_chapter, selected_center_after, selected_conf_after, verify_info = find_current_chapter(img_after)
    verify_geometry_used = bool(verify_info and verify_info.get("geometry_used"))
    verify_threshold = (
        CHAPTER_GEOMETRY_MIN_CONFIDENCE
        if verify_geometry_used
        else CHAPTER_MATCH_THRESHOLD
    )

    if verified_chapter == chapter and selected_conf_after >= verify_threshold:
        write_log(
            f"Chapter ambiguous click verified | "
            f"target={chapter} | verified={verified_chapter} | "
            f"confidence={selected_conf_after:.2f} | center={selected_center_after} | "
            f"threshold={verify_threshold:.2f} | geometry_used={verify_geometry_used}"
        )
        clear_chapter_ambiguous_attempt(
            chapter,
            center,
            "ambiguous_click_verified",
        )
        return True

    write_log(
        f"Chapter ambiguous click verification failed | "
        f"target={chapter} | verified={verified_chapter} | "
        f"confidence={selected_conf_after:.2f} | center={selected_center_after} | "
        f"threshold={verify_threshold:.2f} | geometry_used={verify_geometry_used}"
    )
    return False


def skip_current_route_due_to_navigation_failure(reason, observed=None):
    global current_route_index
    global route_start_time
    global bot_state
    global freeze_start_time
    global current_cycle_number

    route_index = current_route_index
    route = get_current_route()
    observed = observed or {}

    if not route.get("_same_tier_substitute"):
        substitute_ok = try_same_tier_substitution_before_skip(
            route,
            reason,
            observed,
        )

        if substitute_ok:
            route_start_time = time.time()
            bot_state = STATE_FREEZE_AFTER_SWITCH
            freeze_start_time = time.time()
            write_log(
                f"Same-tier substitution completed before route skip | "
                f"original_route={route_index + 1}/{len(ROUTE)} | "
                f"active_target={route_target_label(get_current_route())} | "
                "entering freeze window"
            )
            return True
    else:
        write_log(
            f"Same-tier substitution not retried for substitute route | "
            f"target={route_target_label(route)} | reason={reason}"
        )
        observed["same_tier_substitution"] = {"status": "not_retried_for_substitute_route"}

    if NAVIGATION_FAILURE_POLICY == "pause":
        write_log(
            f"Navigation recovery failed for active route | "
            f"policy=pause | route={route_index + 1}/{len(ROUTE)} | "
            f"target={route_target_label(route)} | reason={reason}"
        )
        write_navigation_failure_report(route_index, route, observed, reason, "paused")
        clear_active_same_tier_substitute("navigation_failure_pause")
        bot_state = STATE_NAVIGATION_FAILED
        log_navigation_failed_marker(reason)
        return False

    state_memory.consecutive_navigation_skips += 1
    skipped_routes_this_session.append({
        "timestamp": now_str(),
        "route_index": route_index + 1,
        "route": route.copy(),
        "reason": reason,
        "observed": observed,
    })

    write_log(
        f"Navigation recovery failed for active route | "
        f"route={route_index + 1}/{len(ROUTE)} | "
        f"target={route_target_label(route)} | reason={reason}"
    )
    write_log(
        f"Route skipped due to navigation failure | "
        f"route={route_index + 1}/{len(ROUTE)} | "
        f"target={route_target_label(route)} | "
        f"consecutive_skips={state_memory.consecutive_navigation_skips}/{MAX_CONSECUTIVE_NAVIGATION_SKIPS}"
    )

    if SHOW_NAVIGATION_FAILURE_WARNING:
        # The GUI pops up a warning for lines starting with "USER WARNING: Navigation failed".
        write_log(
            f"USER WARNING: Navigation failed on Route {route_index + 1}: "
            f"{route_target_label(route)}. The route was skipped and MAA keeps running. "
            "Export a Debug ZIP if you want this analyzed; otherwise you can ignore this message."
        )

    write_navigation_failure_report(route_index, route, observed, reason, "skipped")

    if state_memory.consecutive_navigation_skips >= MAX_CONSECUTIVE_NAVIGATION_SKIPS:
        write_log(
            f"Too many consecutive navigation skips; pausing bot | "
            f"consecutive_skips={state_memory.consecutive_navigation_skips} | "
            f"max={MAX_CONSECUTIVE_NAVIGATION_SKIPS}"
        )
        clear_active_same_tier_substitute("max_consecutive_navigation_skips")
        bot_state = STATE_NAVIGATION_FAILED
        log_navigation_failed_marker("max_consecutive_navigation_skips")
        return False

    previous_index = current_route_index
    previous_route = route
    previous_cycle = current_cycle_number

    current_route_index = (current_route_index + 1) % len(ROUTE)
    clear_active_same_tier_substitute("navigation_failure_skip")

    if current_route_index == 0 and previous_index == len(ROUTE) - 1:
        current_cycle_number += 1

    route_start_time = time.time()
    reset_no_chest_trial_count("route_skipped_navigation_failure")
    reset_route_detection_memory()
    reset_route_navigation_retries("route_skipped_navigation_failure")
    reset_chapter_ambiguous_attempt_scope("route_skipped_navigation_failure")

    next_route = get_current_route()
    log_route_advance_marker(
        previous_index,
        previous_route,
        current_route_index,
        next_route,
        "navigation_failure_skip",
        previous_cycle=previous_cycle,
        next_cycle=current_cycle_number,
    )
    write_log(
        f"Continuing to next route after navigation failure | "
        f"next_route={current_route_index + 1}/{len(ROUTE)} | "
        f"target={route_target_label(next_route)}"
    )

    navigation_ok = navigate_to_current_route_if_enabled()

    if not navigation_ok:
        return False

    bot_state = STATE_FREEZE_AFTER_SWITCH
    freeze_start_time = time.time()
    write_log("Route skip navigation completed. Entering freeze window.")
    return True


def select_difficulty(hwnd, difficulty, recovery_fallback=False):
    """
    Select a difficulty: read the current one from the dropdown, open it, click
    the target row by position, and confirm on the dropdown.
    """
    if difficulty not in DIFFICULTY_TEMPLATES:
        write_log(f"NAV FAILED: unknown difficulty {difficulty}")
        return False

    park_mouse_before_recognition(
        f"difficulty_anchor_detection:{difficulty}",
        hwnd,
        enabled=MOUSE_PARKING_BEFORE_DIFFICULTY_DETECTION,
        recovery_fallback=recovery_fallback,
    )
    img = capture_window(hwnd)
    best_anchor_name, current_anchor_center, best_anchor_conf, _ = find_best_difficulty_anchor(img)

    # 1. If the strongest visible anchor is the target, difficulty is selected.
    if best_anchor_name == difficulty and best_anchor_conf >= DIFFICULTY_MATCH_THRESHOLD:
        write_log(
            f"Difficulty already selected | difficulty={difficulty} | "
            f"anchor_confidence={best_anchor_conf:.2f} | center={current_anchor_center}"
        )
        return True

    # 2. Click the current visible difficulty anchor to open dropdown.
    if current_anchor_center is None or best_anchor_conf < DIFFICULTY_MATCH_THRESHOLD:
        maybe_save_debug_screenshot(
            img,
            folder="debug_screenshots/nav_failures",
            prefix=f"difficulty_anchor_fail_{difficulty}"
        )

        write_log(
            f"NAV FAILED: could not find current difficulty anchor | "
            f"target={difficulty} | best_anchor={best_anchor_name} | "
            f"best_anchor_conf={best_anchor_conf:.2f} | search_region=map_panel"
        )
        return False

    write_log(
        f"Opening difficulty dropdown | "
        f"current_anchor={best_anchor_name} | "
        f"center={current_anchor_center} | confidence={best_anchor_conf:.2f}"
    )

    click_ok = click_window_point(
        hwnd,
        current_anchor_center[0],
        current_anchor_center[1],
        label="difficulty_anchor_open"
    )

    if not click_ok:
        write_log(
            f"NAV FAILED: difficulty anchor click failed safely | "
            f"target={difficulty} | center={current_anchor_center}"
        )
        return False

    # 3. Click the target row by position once the list is open. The rows never
    # move, so no option template is needed; the dropdown confirms the switch.
    list_open, _img, _seen, _conf, _elapsed = wait_for_portal_view(
        hwnd,
        lambda img: (difficulty_list_is_open(img, current_anchor_center), 0.0),
        True,
        DIFFICULTY_LIST_OPEN_TIMEOUT_SECONDS,
    )
    option_center, _row_index = difficulty_dropdown_geometry_option_center(
        current_anchor_center,
        difficulty,
    )

    if not list_open or option_center is None:
        write_log(
            f"NAV FAILED: difficulty list did not open | target={difficulty} | "
            f"list_open={list_open} | option_center={option_center}"
        )
        return False

    write_log(f"Clicking difficulty option by position | difficulty={difficulty} | center={option_center}")

    if not click_window_point(
        hwnd,
        option_center[0],
        option_center[1],
        label=f"difficulty_option_{difficulty}",
    ):
        write_log(
            f"NAV FAILED: difficulty option click failed safely | "
            f"target={difficulty} | center={option_center}"
        )
        return False

    # 4. Verify: the dropdown shows the target and the option list has closed.
    verified, img_after, verified_name, anchor_conf_after, elapsed = wait_for_portal_view(
        hwnd,
        read_settled_difficulty,
        difficulty,
        DIFFICULTY_SWITCH_TIMEOUT_SECONDS,
    )

    if verified:
        write_log(
            f"Difficulty verified | difficulty={difficulty} | "
            f"anchor_confidence={anchor_conf_after:.2f} | after={elapsed:.2f}s"
        )
        return True

    write_log(
        f"NAV WARNING: difficulty option clicked but the dropdown did not confirm it | "
        f"target={difficulty} | verified_anchor={verified_name} | "
        f"anchor_confidence={anchor_conf_after:.2f} | waited={elapsed:.2f}s"
    )
    save_visual_debug_artifacts(
        img_after,
        reason=f"difficulty_verification_failed:{difficulty}",
        roi=REGIONS["map_panel"],
        target_name=DIFFICULTY_TEMPLATES[difficulty]["anchor"],
        confidence=anchor_conf_after,
        threshold=DIFFICULTY_MATCH_THRESHOLD,
    )

    return False


def wait_for_portal_view(hwnd, read_view, expected, timeout):
    """
    Re-read the PORTAL view until read_view(img) returns the expected value,
    instead of sleeping a fixed time after a click.
    Returns (ok, img, seen, confidence, elapsed).
    """
    started = time.time()

    while True:
        time.sleep(PORTAL_VIEW_POLL_SECONDS)
        img = capture_window(hwnd)
        seen, confidence = read_view(img)
        elapsed = time.time() - started

        if seen == expected or elapsed >= timeout:
            return seen == expected, img, seen, confidence, elapsed


def read_settled_difficulty(img):
    """The dropdown's difficulty, once the view under it is readable: the act ribbon, or the Plaguelands tab, which has none."""
    name, _center, confidence, _info = find_best_difficulty_anchor(img)
    view_settled = (
        find_act_ribbon(img)[0] is not None
        or plaguelands_label_center(img) is not None
        or dungeon_tab_shown(img)
    )

    if confidence < DIFFICULTY_MATCH_THRESHOLD or not view_settled:
        return None, confidence

    return name, confidence


def read_act_ribbon(img):
    chapter, _center, confidence = find_act_ribbon(img)
    return chapter, confidence


def click_act_tab_by_position(hwnd, img, chapter):
    """
    Click an act tab at its fixed place under the difficulty dropdown and
    confirm the switch on the act ribbon. Returns False when the tab could not
    be placed or the ribbon did not confirm it, so the template path can run.
    """
    offset = ACT_TAB_OFFSETS_FROM_DIFFICULTY_DROPDOWN.get(chapter)
    _name, anchor_center, anchor_conf, _info = find_best_difficulty_anchor(img)

    if offset is None or anchor_center is None or anchor_conf < DIFFICULTY_MATCH_THRESHOLD:
        return False

    tab_x = anchor_center[0] + offset[0]
    tab_y = anchor_center[1] + offset[1]
    write_log(
        f"Clicking act tab by position | chapter={chapter} | center=({tab_x}, {tab_y}) | "
        f"dropdown_center={anchor_center}"
    )

    if not click_window_point(hwnd, tab_x, tab_y, label=f"act_tab_{chapter}"):
        return False

    verified, _img, seen, confidence, elapsed = wait_for_portal_view(
        hwnd,
        read_act_ribbon,
        chapter,
        ACT_SWITCH_TIMEOUT_SECONDS,
    )

    if verified:
        write_log(
            f"Chapter verified by act ribbon | chapter={chapter} | "
            f"confidence={confidence:.2f} | after={elapsed:.2f}s"
        )
        return True

    write_log(
        f"Act tab position click not confirmed by the ribbon; trying tab templates | "
        f"target={chapter} | ribbon={seen}:{confidence:.2f} | waited={elapsed:.2f}s"
    )
    return False

def select_chapter(hwnd, chapter, recovery_fallback=False):
    """
    Click chapter tab and verify selected chapter template.
    """
    if chapter not in CHAPTER_TEMPLATES:
        write_log(f"NAV FAILED: unknown chapter {chapter}")
        return False

    park_mouse_before_recognition(
        f"chapter_visual_state:{chapter}",
        hwnd,
        enabled=MOUSE_PARKING_BEFORE_CHAPTER_DETECTION,
        recovery_fallback=recovery_fallback,
    )
    img = capture_window(hwnd)
    current_chapter, selected_center, selected_conf, current_info = find_current_chapter(img)
    current_geometry = current_info.get("chapter_geometry") if current_info else None
    current_geometry_used = bool(current_info and current_info.get("geometry_used"))

    write_log(
        f"Chapter visual state | target={chapter} | "
        f"current={current_chapter} | selected_center={selected_center} | "
        f"selected_confidence={selected_conf:.2f} | geometry_used={current_geometry_used}"
    )

    # 1. If target chapter is already selected, no click is needed.
    already_selected_threshold = (
        CHAPTER_GEOMETRY_MIN_CONFIDENCE
        if current_geometry_used
        else CHAPTER_MATCH_THRESHOLD
    )

    if current_chapter == chapter and selected_conf >= already_selected_threshold:
        write_log(
            f"Chapter already selected | chapter={chapter} | "
            f"confidence={selected_conf:.2f} | center={selected_center} | "
            f"threshold={already_selected_threshold:.2f} | geometry_used={current_geometry_used}"
        )
        clear_chapter_ambiguous_attempts_for_chapter(
            chapter,
            "chapter_already_verified",
        )
        return True

    # 2. With a readable ribbon, click the tab by position and let the ribbon confirm it.
    if current_info and current_info.get("ribbon_identity"):
        if click_act_tab_by_position(hwnd, img, chapter):
            return True

        img = capture_window(hwnd)

    # 3. Find the target chapter's visible unselected tab inside map_panel.
    found_tab, tab_center, tab_conf, candidate_info = find_chapter_tab_candidate(
        img,
        chapter
    )

    if not found_tab:
        if candidate_info and candidate_info.get("ambiguous"):
            ambiguous_ok = try_ambiguous_chapter_click_and_verify(
                hwnd,
                chapter,
                tab_center,
                tab_conf,
                candidate_info,
            )

            if ambiguous_ok:
                return True

        geometry = current_geometry

        if geometry is None:
            resolved = candidate_info.get("resolved", []) if candidate_info else []
            geometry = build_chapter_geometry(
                selected_center=selected_center,
                selected_confidence=selected_conf,
                template_identity=current_chapter,
                resolved_candidates=resolved,
            )

        geometry_center = (
            geometry.get("centers", {}).get(chapter)
            if geometry is not None
            else None
        )

        if geometry_center is not None:
            write_log(
                f"Chapter geometry fallback candidate | "
                f"target={chapter} | center={geometry_center} | "
                f"current={current_chapter} | selected_center={selected_center} | "
                f"confidence={selected_conf:.2f} | source={geometry.get('source')} | "
                f"centers={geometry.get('centers')}"
            )
            geometry_ok = try_geometry_chapter_click_and_verify(
                hwnd,
                chapter,
                geometry_center,
                geometry,
                "target_tab_template_missing_or_ambiguous",
            )

            if geometry_ok:
                return True

        maybe_save_debug_screenshot(
            img,
            folder="debug_screenshots/nav_failures",
            prefix=f"chapter_tab_fail_{chapter}"
        )

        write_log(
            f"NAV FAILED: chapter tab not found | "
            f"chapter={chapter} | confidence={tab_conf:.2f} | "
            f"current={current_chapter} | selected_confidence={selected_conf:.2f} | "
            f"search_region=map_panel"
        )
        return False

    write_log(
        f"Clicking chapter tab | chapter={chapter} | "
        f"center={tab_center} | confidence={tab_conf:.2f}"
    )

    click_ok = click_window_point(hwnd, tab_center[0], tab_center[1], label=chapter)

    if not click_ok:
        write_log(
            f"NAV FAILED: chapter tab click failed safely | "
            f"chapter={chapter} | center={tab_center}"
        )
        return False

    time.sleep(0.8)

    # 4. Verify selected chapter.
    park_mouse_before_recognition(
        f"chapter_verify:{chapter}",
        hwnd,
        enabled=MOUSE_PARKING_BEFORE_CHAPTER_DETECTION,
        recovery_fallback=recovery_fallback,
    )
    img_after = capture_window(hwnd)
    verified_chapter, selected_center_after, selected_conf_after, verify_info = find_current_chapter(img_after)
    verify_geometry_used = bool(verify_info and verify_info.get("geometry_used"))
    verify_threshold = (
        CHAPTER_GEOMETRY_MIN_CONFIDENCE
        if verify_geometry_used
        else CHAPTER_MATCH_THRESHOLD
    )

    if verified_chapter == chapter and selected_conf_after >= verify_threshold:
        write_log(
            f"Chapter verified | chapter={chapter} | "
            f"confidence={selected_conf_after:.2f} | center={selected_center_after} | "
            f"threshold={verify_threshold:.2f} | geometry_used={verify_geometry_used}"
        )
        clear_chapter_ambiguous_attempts_for_chapter(
            chapter,
            "chapter_click_verified",
        )
        return True

    write_log(
        f"NAV WARNING: chapter click done but verification failed | "
        f"target={chapter} | verified={verified_chapter} | "
        f"center={selected_center_after} | confidence={selected_conf_after:.2f} | "
        f"threshold={verify_threshold:.2f} | geometry_used={verify_geometry_used}"
    )

    maybe_save_debug_screenshot(
        img_after,
        folder="debug_screenshots/nav_failures",
        prefix=f"chapter_verify_fail_{chapter}"
    )

    return False

def select_difficulty_and_chapter(hwnd, route):
    """
    Select/verify target difficulty and chapter before searching for the level.
    """
    difficulty = route["difficulty"]
    chapter = route["chapter"]

    write_log(
        f"Selecting difficulty/chapter | "
        f"difficulty={difficulty} | chapter={chapter}"
    )

    difficulty_ok = select_difficulty(hwnd, difficulty)

    if not difficulty_ok:
        write_log(f"NAV FAILED: difficulty selection failed | difficulty={difficulty}")
        return False

    chapter_ok = select_chapter(hwnd, chapter)

    if not chapter_ok:
        write_log(f"NAV FAILED: chapter selection failed | chapter={chapter}")
        return False

    write_log(
        f"Difficulty/chapter selection completed | "
        f"difficulty={difficulty} | chapter={chapter}"
    )

    return True


def recover_difficulty(hwnd, route):
    target_difficulty = route["difficulty"]

    for attempt in range(1, NAVIGATION_RECOVERY_MAX_ATTEMPTS + 1):
        reward_result = check_reward_priority_during_recovery(hwnd, f"difficulty_attempt_{attempt}")
        if reward_result == RECOVERY_REWARD_HANDLED:
            return RECOVERY_REWARD_HANDLED

        write_log(
            f"RECOVERY difficulty attempt {attempt}/{NAVIGATION_RECOVERY_MAX_ATTEMPTS} | "
            f"target={target_difficulty} | reset_order={ordered_recovery_difficulties()}"
        )

        reset_difficulty = select_recovery_reset_difficulty(
            hwnd,
            route,
            f"difficulty_attempt_{attempt}",
        )

        if reset_difficulty == RECOVERY_REWARD_HANDLED:
            return RECOVERY_REWARD_HANDLED

        if reset_difficulty is None:
            continue

        target_ok = select_difficulty(
            hwnd,
            target_difficulty,
            recovery_fallback=True,
        )

        write_log(
            f"RECOVERY difficulty result | attempt={attempt} | "
            f"target={target_difficulty} | reset_difficulty={reset_difficulty} | "
            f"success={target_ok}"
        )

        if target_ok:
            return True

    return False


def recover_chapter(hwnd, route):
    target_chapter = route["chapter"]
    target_anchor = find_anchor_level(
        route["difficulty"],
        target_chapter,
        exclude_level=route.get("level")
    )

    if target_anchor is None:
        write_log(
            f"RECOVERY chapter failed: no target chapter anchor available | "
            f"target={target_chapter}"
        )
        return False

    for attempt in range(1, NAVIGATION_RECOVERY_MAX_ATTEMPTS + 1):
        reset_chapter_ambiguous_attempt_scope(f"chapter_recovery_attempt_{attempt}")
        reward_result = check_reward_priority_during_recovery(hwnd, f"chapter_attempt_{attempt}")
        if reward_result == RECOVERY_REWARD_HANDLED:
            return RECOVERY_REWARD_HANDLED

        write_log(
            f"RECOVERY chapter attempt {attempt}/{NAVIGATION_RECOVERY_MAX_ATTEMPTS} | "
            f"target={target_chapter} | reset_order={ordered_recovery_chapters()} | "
            f"target_anchor={target_anchor['level']}"
        )

        reset_anchor = select_recovery_reset_chapter(
            hwnd,
            route,
            f"chapter_attempt_{attempt}",
        )

        if reset_anchor == RECOVERY_REWARD_HANDLED:
            return RECOVERY_REWARD_HANDLED

        if reset_anchor is None:
            continue

        write_log(
            f"Recovery alternate anchor selected; returning to target chapter | "
            f"attempt={attempt} | alternate_anchor={reset_anchor['level']} | "
            f"target_chapter={target_chapter} | target_level={route['level']}"
        )
        target_chapter_ok = select_chapter(
            hwnd,
            target_chapter,
            recovery_fallback=True,
        )

        if not target_chapter_ok:
            write_log(
                f"Recovery target chapter verification failed after alternate anchor | "
                f"attempt={attempt} | alternate_anchor={reset_anchor['level']} | "
                f"target_chapter={target_chapter} | target_level={route['level']}"
            )
            continue

        target_anchor_ok = find_and_click_level_by_template(hwnd, target_anchor)

        write_log(
            f"RECOVERY chapter result | attempt={attempt} | "
            f"target={target_chapter} | target_anchor={target_anchor['level']} | "
            f"success={target_anchor_ok}"
        )

        if target_anchor_ok:
            return True

    return False


def recover_level(hwnd, route):
    anchor = find_anchor_level(
        route["difficulty"],
        route["chapter"],
        exclude_level=route.get("level")
    )

    if anchor is None:
        write_log(
            f"RECOVERY level failed: no same-chapter anchor available | "
            f"target={route['level']} | chapter={route['chapter']}"
        )
        return False

    for attempt in range(1, NAVIGATION_RECOVERY_MAX_ATTEMPTS + 1):
        reward_result = check_reward_priority_during_recovery(hwnd, f"level_attempt_{attempt}")
        if reward_result == RECOVERY_REWARD_HANDLED:
            return RECOVERY_REWARD_HANDLED

        write_log(
            f"RECOVERY level attempt {attempt}/{NAVIGATION_RECOVERY_MAX_ATTEMPTS} | "
            f"target={route['level']} | same_chapter_anchor={anchor['level']}"
        )

        anchor_ok = find_and_click_level_by_template(hwnd, anchor)

        if not anchor_ok:
            write_log(
                f"RECOVERY level anchor selection failed | "
                f"attempt={attempt} | anchor={anchor['level']}"
            )
            continue

        target_ok = find_and_click_level_by_template(hwnd, route)

        write_log(
            f"RECOVERY level result | attempt={attempt} | "
            f"target={route['level']} | anchor={anchor['level']} | success={target_ok}"
        )

        if target_ok:
            return True

    return False


def recover_navigation_hierarchy(hwnd, route, reason):
    write_log(
        f"RECOVERY hierarchy start | reason={reason} | "
        f"target={route['difficulty']} | {route['chapter']} | {route['level']} | "
        f"max_attempts={NAVIGATION_RECOVERY_MAX_ATTEMPTS}"
    )

    reward_result = check_reward_priority_during_recovery(hwnd, "hierarchy_start")
    if reward_result == RECOVERY_REWARD_HANDLED:
        return RECOVERY_REWARD_HANDLED

    difficulty_ok = select_difficulty(
        hwnd,
        route["difficulty"],
        recovery_fallback=True,
    )

    if not difficulty_ok:
        write_log("RECOVERY hierarchy escalating to difficulty recovery.")
        difficulty_ok = recover_difficulty(hwnd, route)

    if difficulty_ok == RECOVERY_REWARD_HANDLED:
        return RECOVERY_REWARD_HANDLED

    if not difficulty_ok:
        root_reset_result = recover_root_reset(
            hwnd,
            route,
            "difficulty_recovery_failed",
        )

        if root_reset_result == RECOVERY_REWARD_HANDLED:
            return RECOVERY_REWARD_HANDLED

        if root_reset_result:
            return True

        img = capture_window(hwnd)
        save_visual_debug_artifacts(
            img,
            reason=f"navigation_recovery_failed:difficulty:{route['difficulty']}",
            roi=REGIONS["map_panel"],
            target_name=DIFFICULTY_TEMPLATES[route["difficulty"]]["anchor"],
            threshold=DIFFICULTY_MATCH_THRESHOLD,
        )
        write_log("RECOVERY hierarchy failed at difficulty verification.")
        return False

    chapter_ok = select_chapter(
        hwnd,
        route["chapter"],
        recovery_fallback=True,
    )

    if not chapter_ok:
        write_log("RECOVERY hierarchy escalating to chapter recovery.")
        chapter_ok = recover_chapter(hwnd, route)

    if chapter_ok == RECOVERY_REWARD_HANDLED:
        return RECOVERY_REWARD_HANDLED

    if not chapter_ok:
        root_reset_result = recover_root_reset(
            hwnd,
            route,
            "chapter_recovery_failed",
        )

        if root_reset_result == RECOVERY_REWARD_HANDLED:
            return RECOVERY_REWARD_HANDLED

        if root_reset_result:
            return True

        img = capture_window(hwnd)
        save_visual_debug_artifacts(
            img,
            reason=f"navigation_recovery_failed:chapter:{route['chapter']}",
            roi=REGIONS["map_panel"],
            target_name=route["chapter"],
            threshold=CHAPTER_MATCH_THRESHOLD,
        )
        write_log("RECOVERY hierarchy failed at chapter verification.")
        return False

    level_ok = recover_level(hwnd, route)

    if level_ok == RECOVERY_REWARD_HANDLED:
        return RECOVERY_REWARD_HANDLED

    if not level_ok:
        write_log("RECOVERY hierarchy escalating level failure to chapter recovery.")

        chapter_recovery_result = recover_chapter(hwnd, route)

        if chapter_recovery_result == RECOVERY_REWARD_HANDLED:
            return RECOVERY_REWARD_HANDLED

        if chapter_recovery_result:
            level_ok = find_and_click_level_by_template(hwnd, route)

    if not level_ok:
        root_reset_result = recover_root_reset(
            hwnd,
            route,
            "level_recovery_failed",
        )

        if root_reset_result == RECOVERY_REWARD_HANDLED:
            return RECOVERY_REWARD_HANDLED

        if root_reset_result:
            return True

        img = capture_window(hwnd)
        save_visual_debug_artifacts(
            img,
            reason=f"navigation_recovery_failed:level:{route['level']}",
            roi=REGIONS["map_panel"],
            target_name=route.get("level_template", route.get("level")),
            threshold=route.get("level_match_threshold", LEVEL_MATCH_THRESHOLD),
        )
        write_log("RECOVERY hierarchy failed at level verification.")
        return False

    write_log(
        f"RECOVERY hierarchy succeeded | "
        f"target={route['difficulty']} | {route['chapter']} | {route['level']}"
    )
    return True


def game_is_on_stage(route):
    """
    True when the route's stage is the game's current one (the green, flagged stage).
    Choosing the difficulty and act and scrolling the map to look don't press a stage.
    """
    if not select_difficulty_and_chapter(GAME_HWND, route):
        return False

    found = find_current_stage_in_open_act(GAME_HWND)

    if found is None:
        return False

    img, dot = found
    level, confidence = read_stage_label_next_to_dot(img, dot, route["chapter"])
    write_log(
        f"Current stage check | current={level or 'label not read'} | target={route['level']} | "
        f"label_confidence={confidence:.2f}"
    )
    return level == route["level"]


def navigate_to_current_route_if_enabled(activate_boss_gate=False, moving_to_another_stage=False):
    global bot_state

    route = get_current_route()
    clear_stale_reward_navigation_interruption("new_route_navigation")
    reset_chapter_ambiguous_attempt_scope("new_route_navigation")

    log_route_start_marker(current_route_index, route)

    if not ENABLE_ROUTE_NAVIGATION:
        write_log(
            f"DRY RUN NAV: route navigation disabled | "
            f"target={route['difficulty']} | {route['chapter']} | {route['level']}"
        )
        return False

    write_log(
        f"Starting route navigation | "
        f"target={route['difficulty']} | {route['chapter']} | {route['level']}"
    )

    # The Cube takes PORTAL's place on the right when it is left open.
    if switch_right_panel("portal") is None:
        write_log("Route navigation: PORTAL is not showing and could not be opened")

    # Pressing the stage the game is already on restarts its progress, so look first,
    # unless the bot is just leaving another stage for this one.
    if not moving_to_another_stage and game_is_on_stage(route):
        write_log(
            f"Already on the route's stage; not pressing it again | "
            f"target={route['difficulty']} | {route['chapter']} | {route['level']}"
        )
        reset_consecutive_navigation_skips("already_on_route_stage")
        reset_route_navigation_retries("already_on_route_stage")

        if activate_boss_gate:
            reset_route_detection_memory()
            bot_state = STATE_LOOK_FOR_BOSS

        return True

    selected = select_difficulty_and_chapter(GAME_HWND, route)

    if not selected:
        write_log(f"Route navigation FAILED during difficulty/chapter selection for {route['name']}")
        recovered = recover_navigation_hierarchy(
            GAME_HWND,
            route,
            reason="difficulty_or_chapter_selection_failed"
        )

        if recovered == RECOVERY_REWARD_HANDLED:
            consume_reward_navigation_interruption("difficulty_or_chapter_selection_failed")
            return True

        if not recovered:
            _, observed = check_route_target_invariant(
                GAME_HWND,
                route,
                "recovery_failed_after_difficulty_or_chapter_selection",
            )
            return skip_current_route_due_to_navigation_failure(
                "difficulty_or_chapter_selection_failed_after_recovery",
                observed,
            )

        reset_route_navigation_retries("route_navigation_recovery_success")
        write_log(f"Route navigation recovered for {route['name']} | {route['level']}")

        invariant_ok, observed = check_route_target_invariant(
            GAME_HWND,
            route,
            "after_difficulty_or_chapter_recovery",
        )

        if not invariant_ok:
            return skip_current_route_due_to_navigation_failure(
                "target_invariant_failed_after_difficulty_or_chapter_recovery",
                observed,
            )

        reset_consecutive_navigation_skips("route_navigation_recovery_success")

        if activate_boss_gate:
            reset_route_detection_memory()
            bot_state = STATE_LOOK_FOR_BOSS
            write_log("Manual navigation recovery completed. Now looking for boss warning.")

        return True

    success = find_and_click_level_by_template(GAME_HWND, route)

    if not success:
        write_log(f"Route navigation level selection failed; starting recovery for {route['name']} | {route['level']}")
        success = recover_navigation_hierarchy(
            GAME_HWND,
            route,
            reason="level_selection_failed"
        )

    if success == RECOVERY_REWARD_HANDLED:
        consume_reward_navigation_interruption("level_selection_failed")
        return True

    if success:
        invariant_ok, observed = check_route_target_invariant(
            GAME_HWND,
            route,
            "after_route_navigation",
        )

        if not invariant_ok:
            write_log(
                f"Route navigation reported success but final target invariant failed; "
                f"attempting recovery before skip | target={route_target_label(route)}"
            )
            recovered = recover_navigation_hierarchy(
                GAME_HWND,
                route,
                reason="target_invariant_failed_after_navigation"
            )

            if recovered == RECOVERY_REWARD_HANDLED:
                consume_reward_navigation_interruption("target_invariant_failed_after_navigation")
                return True

            if not recovered:
                return skip_current_route_due_to_navigation_failure(
                    "target_invariant_failed_after_navigation_and_recovery",
                    observed,
                )

            invariant_ok, observed = check_route_target_invariant(
                GAME_HWND,
                route,
                "after_target_invariant_recovery",
            )

            if not invariant_ok:
                return skip_current_route_due_to_navigation_failure(
                    "target_invariant_failed_after_recovery",
                    observed,
                )

        reset_consecutive_navigation_skips("route_navigation_success")
        reset_route_navigation_retries("route_navigation_success")
        write_log(f"Route navigation completed for {route['name']} | {route['level']}")

        if activate_boss_gate:
            reset_route_detection_memory()
            bot_state = STATE_LOOK_FOR_BOSS
            write_log("Manual navigation completed. Now looking for boss warning.")
    else:
        write_log(f"Route navigation FAILED for {route['name']} | {route['level']}")
        _, observed = check_route_target_invariant(
            GAME_HWND,
            route,
            "navigation_failed_after_recovery",
        )
        return skip_current_route_due_to_navigation_failure(
            "level_selection_failed_after_recovery",
            observed,
        )

    return success

def crop_around(screenshot, center, region):
    x1, y1, x2, y2 = region
    return screenshot[center[1] + y1:center[1] + y2, center[0] + x1:center[0] + x2]


def plaguelands_label_center(screenshot):
    """Center of the "Contamination" label; it only shows on the Plaguelands tab."""
    return find_template_center(screenshot, PLAGUELANDS_LABEL_TEMPLATE_PATH, PLAGUELANDS_MATCH_THRESHOLD)


def contamination_share(screenshot, label):
    """How full the Contamination bar is, read on rows above the number and its purple glow."""
    strip = cv2.cvtColor(crop_around(screenshot, label, PLAGUELANDS_BAR_REGION), cv2.COLOR_BGR2HSV)
    purple = cv2.inRange(strip, PLAGUELANDS_BAR_HSV_LOWER, PLAGUELANDS_BAR_HSV_UPPER)
    return float(((purple > 0).mean(axis=0) > 0.5).mean())


def plague_intensity_arrow_lit(screenshot, label, arrow):
    """
    The arrows beside the Plague Intensity are bright while it can move that way: down is
    grey at 1, up is grey at the highest unlocked.
    """
    region = PLAGUELANDS_INTENSITY_ARROWS[arrow][1]
    crop = cv2.cvtColor(crop_around(screenshot, label, region), cv2.COLOR_BGR2HSV)
    bright = cv2.inRange(crop, PLAGUELANDS_ARROW_BRIGHT_HSV_LOWER, PLAGUELANDS_ARROW_BRIGHT_HSV_UPPER)
    return cv2.countNonZero(bright) >= PLAGUELANDS_ARROW_MIN_BRIGHT_PIXELS


def plague_intensity_number(screenshot, label):
    return cv2.cvtColor(crop_around(screenshot, label, PLAGUELANDS_INTENSITY_NUMBER_REGION), cv2.COLOR_BGR2GRAY)


def plague_intensity_number_changed(before, screenshot, label):
    changed = cv2.absdiff(before, plague_intensity_number(screenshot, label)) > 60
    return cv2.countNonZero(changed.astype(np.uint8)) >= PLAGUELANDS_NUMBER_CHANGED_PIXELS


def inside_plaguelands(screenshot, label):
    """The stage's name under its dot is green only while the hero is on it."""
    name = cv2.cvtColor(crop_around(screenshot, label, PLAGUELANDS_STAGE_NAME_REGION), cv2.COLOR_BGR2HSV)
    green = cv2.inRange(name, CURRENT_STAGE_GREEN_HSV_LOWER, CURRENT_STAGE_GREEN_HSV_UPPER)
    return cv2.countNonZero(green) >= PLAGUELANDS_STAGE_NAME_MIN_GREEN_PIXELS


def open_plaguelands_tab(difficulty):
    """Show a difficulty's Plaguelands tab. Returns the label center, or None without that tab."""
    if switch_right_panel("portal") is None or not select_difficulty(GAME_HWND, difficulty):
        return None

    screenshot = capture_window(GAME_HWND)
    label = plaguelands_label_center(screenshot)

    if label is not None:
        return label

    _name, dropdown, _confidence, _info = find_best_difficulty_anchor(screenshot)

    if dropdown is None:
        return None

    # The first click on an inactive game window may only activate it, hence the retry.
    for attempt in (1, 2):
        click_window_point(
            GAME_HWND,
            dropdown[0] + PLAGUELANDS_TAB_OFFSET_FROM_DROPDOWN[0],
            dropdown[1] + PLAGUELANDS_TAB_OFFSET_FROM_DROPDOWN[1],
            label=f"plaguelands_tab_{attempt}",
            settle_seconds=0,
        )
        shown, screenshot = wait_for_screen(lambda s: plaguelands_label_center(s) is not None, 1.0)

        if shown:
            return plaguelands_label_center(screenshot)

    return None


def leave_plaguelands_tab():
    """
    Go back to an act. With the hero on a Torment stage, switching from this tab to Normal,
    which has no such tab, renames the dropdown but leaves the Torment map showing.
    """
    click_act_tab_by_position(GAME_HWND, capture_window(GAME_HWND), get_current_route()["chapter"])


def press_plague_intensity_arrow(label, arrow, steps=PLAGUELANDS_MAX_INTENSITY_CLICKS):
    """
    Press an arrow until it turns grey or the Plague Intensity has moved `steps` times. A step
    counts once the number changes: the first click on an inactive window only activates it.
    Returns the steps moved.
    """
    offset = PLAGUELANDS_INTENSITY_ARROWS[arrow][0]
    moved = 0

    for _ in range(PLAGUELANDS_MAX_INTENSITY_CLICKS):
        screenshot = capture_window(GAME_HWND)

        if moved >= steps or not plague_intensity_arrow_lit(screenshot, label, arrow):
            break

        before = plague_intensity_number(screenshot, label)
        click_window_point(
            GAME_HWND,
            label[0] + offset[0],
            label[1] + offset[1],
            label=f"plague_intensity_{arrow}",
            settle_seconds=0,
        )

        if wait_for_screen(lambda s: plague_intensity_number_changed(before, s, label), 1.0)[0]:
            moved += 1

    return moved


def set_plague_intensity(label):
    """
    Set the Plague Intensity chosen in the GUI. The highest: press up until the arrow turns
    grey. A number: press down to 1, then up to the number, or to the highest unlocked below
    it. Returns the intensity, or None for the highest, whose number the bot can't read.
    """
    if PLAGUELANDS_INTENSITY == "highest":
        moved = press_plague_intensity_arrow(label, "up")
        write_log(f"Plague Intensity set to the highest unlocked | steps_up={moved}")
        return None

    wanted = int(PLAGUELANDS_INTENSITY)
    moved_down = press_plague_intensity_arrow(label, "down")
    intensity = 1 + press_plague_intensity_arrow(label, "up", wanted - 1)
    write_log(
        f"Plague Intensity set | wanted={wanted} | set={intensity} | steps_down={moved_down}"
        + (" | the highest unlocked is lower" if intensity < wanted else "")
    )
    return intensity


@stats_guard
def stats_plague_start(difficulty, reason, intensity):
    """The picture shows the Plague Intensity and Contamination as the game prints them."""
    screenshot = capture_window(GAME_HWND)
    label = plaguelands_label_center(screenshot)
    stats.write(
        "plague_start",
        difficulty=difficulty,
        reason=reason,
        difficulty_choice=PLAGUELANDS_DIFFICULTY,
        intensity=intensity,
        intensity_choice=PLAGUELANDS_INTENSITY,
        share=round(contamination_share(screenshot, label), 3) if label is not None else None,
        picture=stats.save_picture("plaguelands-start", screenshot),
    )


def start_plaguelands_run(difficulty, reason, intensity=None):
    global bot_state, plaguelands_difficulty, plaguelands_last_clear_at, plaguelands_outside_reads
    global plaguelands_started_at, plaguelands_clears, plaguelands_chest_opens

    bot_state = STATE_PLAGUELANDS
    plaguelands_difficulty = difficulty
    plaguelands_last_clear_at = time.time()
    plaguelands_outside_reads = 0
    plaguelands_started_at = time.time()
    plaguelands_clears = 0
    plaguelands_chest_opens = 0
    reset_no_chest_trial_count("plaguelands_run")
    reset_route_detection_memory()
    write_log(f"Plaguelands run started | difficulty={difficulty} | reason={reason}")
    stats_plague_start(difficulty, reason, intensity)


def enter_plaguelands(difficulty, label):
    intensity = set_plague_intensity(label)

    for attempt in (1, 2):
        click_window_point(
            GAME_HWND,
            label[0] + PLAGUELANDS_STAGE_DOT_OFFSET[0],
            label[1] + PLAGUELANDS_STAGE_DOT_OFFSET[1],
            label=f"plaguelands_stage_{attempt}",
            settle_seconds=0,
        )

        if wait_for_screen(lambda s: inside_plaguelands(s, label), 3.0)[0]:
            start_plaguelands_run(difficulty, "Contamination over the limit", intensity)
            return True

    write_log(f"Plaguelands: pressed the stage but the game didn't enter it | difficulty={difficulty}")
    return False


def plaguelands_difficulties_to_try():
    """
    The chosen difficulty first. Guardrail: when it shows no Plaguelands tab (not unlocked
    yet), the hardest difficulty that does.
    """
    others = [difficulty for difficulty in PLAGUELANDS_DIFFICULTY_ORDER if difficulty != PLAGUELANDS_DIFFICULTY]
    return others if PLAGUELANDS_DIFFICULTY == "hardest" else [PLAGUELANDS_DIFFICULTY] + others


def maybe_enter_plaguelands():
    """
    Every few minutes, read Contamination on the PORTAL's Plaguelands tab and enter when it
    is over the limit. Reading only changes the view; no stage is pressed.
    """
    global last_contamination_check_at, plaguelands_given_up

    if (
        not PLAGUELANDS_ENABLED
        or plaguelands_given_up
        or bot_state != STATE_LOOK_FOR_BOSS
        or state_memory.orphan_blue_chest_first_seen != 0
        or time.time() - last_contamination_check_at < PLAGUELANDS_CHECK_MINUTES * 60
    ):
        return False

    last_contamination_check_at = time.time()
    difficulties = plaguelands_difficulties_to_try()

    for difficulty in difficulties:
        label = open_plaguelands_tab(difficulty)

        if label is None and difficulty == PLAGUELANDS_DIFFICULTY:
            write_log(f"Plaguelands: {difficulty}, the difficulty chosen, shows no Plaguelands tab; using the hardest that does")

        if label is not None:
            share = contamination_share(capture_window(GAME_HWND), label)
            write_log(
                f"Contamination check | difficulty={difficulty} | share={share:.3f} | "
                f"needs_over={PLAGUELANDS_MIN_CONTAMINATION_SHARE:.3f}"
            )
            stats.write("contamination", difficulty=difficulty, share=round(share, 3), needs_over=PLAGUELANDS_MIN_CONTAMINATION_SHARE)

            if share > PLAGUELANDS_MIN_CONTAMINATION_SHARE and enter_plaguelands(difficulty, label):
                return True

            leave_plaguelands_tab()
            return False

    plaguelands_given_up = True
    write_log(f"Plaguelands: no Plaguelands tab on {', '.join(difficulties)}; not checking again this run")
    return False


def resume_plaguelands_run():
    """When the bot starts with the hero already in the Plaguelands, stay there instead of pressing the plan's stage."""
    if not PLAGUELANDS_ENABLED:
        return False

    for difficulty in PLAGUELANDS_DIFFICULTY_ORDER:
        label = open_plaguelands_tab(difficulty)

        if label is not None and inside_plaguelands(capture_window(GAME_HWND), label):
            start_plaguelands_run(difficulty, "already there when the bot started")
            return True

    leave_plaguelands_tab()
    return False


def finish_plaguelands_run(reason):
    global current_route_index, last_contamination_check_at

    write_log(f"Plaguelands run finished | reason={reason}; back to the first stage of the plan")
    stats.write(
        "plague_end",
        reason=reason,
        minutes=round((time.time() - plaguelands_started_at) / 60, 1),
        clears_seen=plaguelands_clears,
        chest_openings=plaguelands_chest_opens,
    )
    current_route_index = 0
    last_contamination_check_at = time.time()
    clear_active_same_tier_substitute("plaguelands_run_finished")
    leave_plaguelands_tab()
    navigate_to_startup_route()


def open_plaguelands_chests(detections, screenshot):
    """Open what has queued and stash it. Plaguelands chests have bubbles of their own."""
    global plaguelands_last_chest_open_at, plaguelands_chest_opens

    now = time.time()

    if now - plaguelands_last_chest_open_at < PLAGUELANDS_CHEST_OPEN_COOLDOWN_SECONDS:
        return

    chest = max(detections, key=lambda d: d["confidence"])["center_full"] if detections else None
    chest = chest or find_template_center(screenshot, PLAGUELANDS_BLUE_CHEST_TEMPLATE_PATH, PLAGUELANDS_MATCH_THRESHOLD)

    if chest is None:
        return

    plaguelands_last_chest_open_at = now
    plaguelands_chest_opens += 1
    stats.write("plague_chests", queued=queued_chests(screenshot))
    open_queued_chests(GAME_HWND, chest[0], chest[1], "plaguelands")
    time.sleep(0.25)
    try_move_backpack_to_storage_after_blue_chest()


def run_plaguelands_tick(img, detections, clear_visible):
    """One look at the game during a Plaguelands run: watch for its end, open chests, stash."""
    global plaguelands_given_up, plaguelands_last_clear_at, plaguelands_outside_reads, plaguelands_last_tab_try_at
    global plaguelands_clears

    info = {
        "state": bot_state,
        "boss_visible": False,
        "blue_chest_visible": False,
        "blue_log_visible": False,
        "message": "Plaguelands run",
    }
    now = time.time()

    if clear_visible:
        if now - plaguelands_last_clear_at > 30:
            write_log(f"Plaguelands stage cleared | seconds_since_last={now - plaguelands_last_clear_at:.0f}")
            plaguelands_clears += 1
            stats.write("plague_clear", seconds=round(now - plaguelands_last_clear_at, 1))

        plaguelands_last_clear_at = now

    if now - plaguelands_last_clear_at > PLAGUELANDS_NO_CLEAR_MINUTES * 60:
        plaguelands_given_up = True
        write_log(
            f"WARNING: no Plaguelands clear for {PLAGUELANDS_NO_CLEAR_MINUTES:.0f} minutes; "
            "leaving and not entering again until the bot restarts"
        )
        finish_plaguelands_run("no clear")
        return info

    label = plaguelands_label_center(img)

    if label is None:
        # A Cube run or a click by hand changed the view; only look again, nothing is pressed.
        if now - plaguelands_last_tab_try_at >= PLAGUELANDS_TAB_RETRY_SECONDS:
            plaguelands_last_tab_try_at = now
            open_plaguelands_tab(plaguelands_difficulty)

        return info

    if inside_plaguelands(img, label):
        plaguelands_outside_reads = 0
    else:
        plaguelands_outside_reads += 1

        if plaguelands_outside_reads >= PLAGUELANDS_OUTSIDE_READS_TO_FINISH:
            finish_plaguelands_run("the game left the Plaguelands")
            return info

    open_plaguelands_chests(detections, img)
    return info


def read_shining_rift(screenshot):
    """
    (center of the stored-rift bolt, white pixels of its "stored/max" count), or None when no
    rift is stored: the game hides the bolt then.
    """
    bolt = load_template(SHINING_RIFT_BOLT_TEMPLATE_PATH)
    slash = load_template(SHINING_RIFT_COUNT_SLASH_TEMPLATE_PATH)

    if screenshot is None or bolt is None or slash is None:
        return None

    mask = cv2.merge([(bolt.max(axis=2) > 0).astype(np.uint8)] * 3)
    height, width = bolt.shape[:2]
    left, right = SHINING_RIFT_SEARCH_X
    count_left, count_top, count_right, count_bottom = SHINING_RIFT_COUNT_REGION
    text_left, text_top, text_right, text_bottom = SHINING_RIFT_COUNT_TEXT_REGION

    for region_name in BATTLE_SEARCH_REGION_NAMES:
        _x1, y1, _x2, y2 = REGIONS[region_name]
        band = screenshot[y1:y2, left:right]

        if band.shape[0] < height or band.shape[1] < width:
            continue

        result = np.nan_to_num(
            cv2.matchTemplate(band, bolt, cv2.TM_CCORR_NORMED, mask=mask), nan=0, posinf=0, neginf=0
        )
        _low, score, _low_at, (x, y) = cv2.minMaxLoc(result)

        if score < SHINING_RIFT_BOLT_THRESHOLD:
            continue

        x, y = left + x, y1 + y
        count_x, count_y = x + count_left, max(0, y + count_top)
        count = screenshot[count_y:y + count_bottom, count_x:x + count_right]

        if count.shape[0] < slash.shape[0] or count.shape[1] < slash.shape[1]:
            continue

        found = np.nan_to_num(cv2.matchTemplate(count, slash, cv2.TM_CCOEFF_NORMED), nan=0, posinf=0, neginf=0)
        _low, slash_score, _low_at, (slash_x, slash_y) = cv2.minMaxLoc(found)

        if slash_score < SHINING_RIFT_COUNT_THRESHOLD:
            continue

        slash_x, slash_y = count_x + slash_x, count_y + slash_y
        text = screenshot[slash_y + text_top:slash_y + text_bottom, slash_x + text_left:slash_x + text_right]
        return (x + width // 2, y + height // 2), text.min(axis=2) >= 200

    return None


def find_shining_rift(screenshot):
    found = read_shining_rift(screenshot)
    return None if found is None else found[0]


def shining_rift_count_changed(before, after):
    return before.shape != after.shape or int((before != after).sum()) >= SHINING_RIFT_COUNT_CHANGED_PIXELS


def wait_until_in_shining_rift(count_before):
    """
    In the rift once the bolt stays gone, or its count reads different twice in a row (a hit
    effect crossing the count changes one read).
    """
    started = time.time()
    gone_since = None
    changed_reads = 0

    while time.time() - started < SHINING_RIFT_ENTRY_SECONDS:
        found = read_shining_rift(capture_window(GAME_HWND))

        if found is None:
            gone_since = gone_since or time.time()
            changed_reads = 0

            if time.time() - gone_since >= SHINING_RIFT_GONE_SECONDS:
                return True
        else:
            gone_since = None
            changed_reads = changed_reads + 1 if shining_rift_count_changed(count_before, found[1]) else 0

            if changed_reads >= 2:
                return True

        time.sleep(0.2)

    return False


def wait_for_shining_rift_result():
    """The sealed chest breaks with a CLEAR, then the game takes the hero back to the stage."""
    clear_template = load_template(CLEAR_TEMPLATE_PATH)
    started = time.time()
    clear_seen = False

    while time.time() - started < SHINING_RIFT_TIMEOUT_SECONDS:
        try:
            screenshot = capture_window(GAME_HWND)
        except Exception as e:
            write_log(f"Shining Rift watch screenshot failed | error={e}")
            time.sleep(1.0)
            continue

        if screenshot is None:
            time.sleep(1.0)
            continue

        clear_visible, _clear_confidence, _match_info = detect_clear_screen(screenshot, clear_template)

        if clear_visible:
            clear_seen = True
        elif clear_seen:
            time.sleep(SHINING_RIFT_RETURN_SECONDS)
            return True

        time.sleep(0.25)

    return False


def open_shining_rift_chest():
    """The rift's chest queues in a bubble of its own: open it like the others, then stash."""
    screenshot = capture_window(GAME_HWND)
    chest = find_template_center(screenshot, SHINING_RIFT_CHEST_TEMPLATE_PATH, CHEST_BUBBLE_MATCH_THRESHOLD)

    if chest is None:
        write_log("Shining Rift chest not found after the rift; nothing to open")
        return False

    open_queued_chests(GAME_HWND, chest[0], chest[1], "shining_rift")
    time.sleep(0.25)
    try_move_backpack_to_storage_after_non_blue_box()
    return True


def enter_shining_rift():
    """Use one stored rift. Afterwards the stage has started over, so the bot starts it over too."""
    global bot_state, freeze_start_time, shining_rift_next_try_at, shining_rift_failures

    started = time.time()
    found = read_shining_rift(capture_window(GAME_HWND))

    if found is None:
        return False

    bolt, count_before = found
    write_log(f"Shining Rift stored; entering it | bolt=({bolt[0]}, {bolt[1]})")

    if not (
        click_window_point(GAME_HWND, bolt[0], bolt[1], label="enter_shining_rift")
        and wait_until_in_shining_rift(count_before)
    ):
        shining_rift_failures += 1
        shining_rift_next_try_at = time.time() + SHINING_RIFT_RETRY_SECONDS
        write_log(
            f"Shining Rift not entered: the bolt is still there | "
            f"failures={shining_rift_failures}/{SHINING_RIFT_MAX_FAILURES} | "
            f"next_try_in={SHINING_RIFT_RETRY_SECONDS}s"
        )
        picture = stats.save_picture("shining-rift-not-entered", capture_window(GAME_HWND))
        stats_chore("shining_rift", time.time() - started, outcome="not_entered", picture=picture)
        return False

    cleared = wait_for_shining_rift_result()
    queued = queued_chests(capture_window(GAME_HWND))
    write_log(
        f"Shining Rift {'cleared' if cleared else 'gave no CLEAR'} | "
        f"seconds={time.time() - started:.0f} | queued={queued}"
    )

    if not cleared:
        stats.save_picture("shining-rift-no-clear", capture_window(GAME_HWND))

    opened = open_shining_rift_chest()
    stats_chore(
        "shining_rift",
        time.time() - started,
        outcome="cleared" if cleared else "no_clear",
        queued=queued,
        chest_opened=opened,
    )
    reset_route_detection_memory()
    bot_state = STATE_FREEZE_AFTER_SWITCH
    freeze_start_time = time.time()
    write_log("Back from the Shining Rift; the stage starts over. Entering freeze window.")
    return True


def dungeon_point(dropdown, offset):
    return dropdown[0] + offset[0], dropdown[1] + offset[1]


def dungeon_tab_shown(screenshot):
    return screenshot is not None and find_template_center(
        screenshot, DUNGEON_TAB_BANNER_TEMPLATE_PATH, DUNGEON_MATCH_THRESHOLD
    ) is not None


def in_dungeon(screenshot):
    """Inside a dungeon its HUD (the dungeon's icon over its tier) takes the chest bubbles' place."""
    if screenshot is None:
        return False

    for dungeon in DUNGEONS.values():
        template = load_template(dungeon["hud"])

        for region_name in BATTLE_SEARCH_REGION_NAMES:
            x1, y1, x2, y2 = REGIONS[region_name]
            band = screenshot[y1:y2, x1:x2]

            if (
                band.shape[0] >= template.shape[0]
                and band.shape[1] >= template.shape[1]
                and match_template(band, template)["confidence"] >= DUNGEON_HUD_MATCH_THRESHOLD
            ):
                return True

    return False


def dungeon_results_shown(screenshot):
    return screenshot is not None and find_template_center(
        screenshot, DUNGEON_RESULTS_TITLE_TEMPLATE_PATH, DUNGEON_MATCH_THRESHOLD
    ) is not None


def open_dungeon_tab(difficulty):
    """Show the difficulty's Dungeon tab in the PORTAL. Returns the dropdown's center, or None."""
    if switch_right_panel("portal") is None or not select_difficulty(GAME_HWND, difficulty):
        return None

    screenshot = capture_window(GAME_HWND)
    _name, dropdown, _confidence, _info = find_best_difficulty_anchor(screenshot)

    if dropdown is None:
        return None

    if dungeon_tab_shown(screenshot):
        return dropdown

    # The first click on an inactive game window may only activate it, hence the retry.
    for attempt in (1, 2):
        click_window_point(
            GAME_HWND, *dungeon_point(dropdown, DUNGEON_TAB_OFFSET_FROM_DROPDOWN),
            label=f"dungeon_tab_{attempt}", settle_seconds=0,
        )

        if wait_for_screen(dungeon_tab_shown, 1.0)[0]:
            return dropdown

    write_log(f"Dungeon tab could not be opened | difficulty={difficulty}")
    return None


def dungeon_arrow_lit(screenshot, dropdown, dungeon, arrow):
    """A level arrow is bright while the level can move that way: down greys at 1, up at the highest unlocked."""
    x, y = dungeon_point(dropdown, DUNGEONS[dungeon][arrow])
    left, top, right, bottom = DUNGEON_ARROW_REGION
    hsv = cv2.cvtColor(screenshot[y + top:y + bottom, x + left:x + right], cv2.COLOR_BGR2HSV)
    bright = cv2.inRange(hsv, PLAGUELANDS_ARROW_BRIGHT_HSV_LOWER, PLAGUELANDS_ARROW_BRIGHT_HSV_UPPER)
    return cv2.countNonZero(bright) >= PLAGUELANDS_ARROW_MIN_BRIGHT_PIXELS


def dungeon_level_number(screenshot, dropdown, dungeon):
    x, y = dungeon_point(dropdown, DUNGEONS[dungeon]["number"])
    left, top, right, bottom = DUNGEON_NUMBER_REGION
    return cv2.cvtColor(screenshot[y + top:y + bottom, x + left:x + right], cv2.COLOR_BGR2GRAY)


def press_dungeon_level_arrow(dropdown, dungeon, arrow, steps=DUNGEON_MAX_LEVEL_CLICKS):
    """
    Press a level arrow until it turns grey or the level has moved `steps` times. A step counts
    once the number changes: the first click on an inactive window only activates it.
    Returns the steps moved.
    """
    moved = 0

    for _ in range(DUNGEON_MAX_LEVEL_CLICKS):
        screenshot = capture_window(GAME_HWND)

        if moved >= steps or screenshot is None or not dungeon_arrow_lit(screenshot, dropdown, dungeon, arrow):
            break

        before = dungeon_level_number(screenshot, dropdown, dungeon)
        click_window_point(
            GAME_HWND, *dungeon_point(dropdown, DUNGEONS[dungeon][arrow]),
            label=f"dungeon_{dungeon}_level_{arrow}", settle_seconds=0,
        )

        def changed(shot):
            difference = cv2.absdiff(before, dungeon_level_number(shot, dropdown, dungeon)) > 60
            return cv2.countNonZero(difference.astype(np.uint8)) >= PLAGUELANDS_NUMBER_CHANGED_PIXELS

        if wait_for_screen(changed, 1.0)[0]:
            moved += 1

    return moved


def set_dungeon_level(dropdown, dungeon):
    """
    The level chosen in the GUI. The highest: press up until the arrow greys. A number: press
    down to 1, then up to it, or to the highest unlocked below it. The game keeps a level per
    dungeon but lowers it when another difficulty has fewer unlocked, so it is set every time.
    """
    name = DUNGEONS[dungeon]["name"]

    if DUNGEON_LEVEL == "highest":
        moved = press_dungeon_level_arrow(dropdown, dungeon, "up")
        write_log(f"Dungeon level set to the highest unlocked | dungeon={name} | steps_up={moved}")
        return "highest"

    wanted = int(DUNGEON_LEVEL)
    moved_down = press_dungeon_level_arrow(dropdown, dungeon, "down")
    level = 1 + press_dungeon_level_arrow(dropdown, dungeon, "up", wanted - 1)
    write_log(
        f"Dungeon level set | dungeon={name} | wanted={wanted} | set={level} | steps_down={moved_down}"
        + (" | the highest unlocked is lower" if level < wanted else "")
    )
    return level


def read_dungeon_gate(dropdown, dungeon):
    """
    Hover the dungeon and read the box it opens: its last line is "Enter" while a Dungeon
    Soulstone is held, and "Not enough Soulstones." without one. Returns "enter", "no_key",
    or None when no box opened.
    """
    x, y = dungeon_point(dropdown, DUNGEONS[dungeon]["orb"])
    _client_x, _client_y, screen_x, screen_y, _scaling = screenshot_local_to_click_coordinates(
        GAME_HWND, x, y, label=f"dungeon_{dungeon}_hover"
    )

    if not input_controller.hover_screen_point(screen_x, screen_y, label=f"dungeon_{dungeon}_hover"):
        return None

    started = time.time()

    while time.time() - started < DUNGEON_HOVER_WAIT_SECONDS:
        time.sleep(0.2)
        screenshot = capture_window(GAME_HWND)

        if screenshot is None:
            continue

        if find_template_center(screenshot, DUNGEON_NO_SOULSTONE_TEMPLATE_PATH, DUNGEON_MATCH_THRESHOLD) is not None:
            return "no_key"

        if find_template_center(screenshot, DUNGEON_ENTER_HINT_TEMPLATE_PATH, DUNGEON_MATCH_THRESHOLD) is not None:
            return "enter"

    return None


def close_dungeon_results():
    """The DUNGEON RESULTS window closes by itself after about 4 s; press Exit if it stays."""
    if wait_for_screen(lambda shot: not dungeon_results_shown(shot), DUNGEON_RESULTS_CLOSE_SECONDS)[0]:
        return True

    exit_button = find_template_center(
        capture_window(GAME_HWND), DUNGEON_RESULTS_EXIT_TEMPLATE_PATH, DUNGEON_MATCH_THRESHOLD
    )

    if exit_button is not None:
        click_window_point(GAME_HWND, *exit_button, label="dungeon_results_exit", settle_seconds=0)

    return wait_for_screen(lambda shot: not dungeon_results_shown(shot), 3.0)[0]


def run_dungeon(dropdown, dungeon):
    """
    Enter the dungeon and see it through to its results. The game may enter again by itself
    (its automatic re-entry), so a run that starts right after the results is waited for too.
    Returns the runs finished.
    """
    name = DUNGEONS[dungeon]["name"]
    click_window_point(
        GAME_HWND, *dungeon_point(dropdown, DUNGEONS[dungeon]["orb"]),
        label=f"enter_dungeon_{dungeon}", settle_seconds=0,
    )
    # Its box would otherwise stay open over the PORTAL.
    input_controller.rest_mouse(GAME_HWND, reason=f"entered_dungeon_{dungeon}")

    if not wait_for_screen(in_dungeon, DUNGEON_ENTRY_SECONDS)[0]:
        write_log(f"Dungeon not entered | dungeon={name}")
        stats.save_picture("dungeon-not-entered", capture_window(GAME_HWND))
        return 0

    runs = 0

    while runs < DUNGEON_MAX_RUNS_EACH:
        started = time.time()

        if not wait_for_screen(dungeon_results_shown, DUNGEON_RUN_TIMEOUT_SECONDS, interval=0.25)[0]:
            write_log(f"Dungeon results not seen | dungeon={name} | waited={time.time() - started:.0f}s")
            stats.save_picture("dungeon-no-results", capture_window(GAME_HWND))
            break

        runs += 1
        write_log(f"Dungeon run finished | dungeon={name} | run={runs} | seconds={time.time() - started:.0f}")
        close_dungeon_results()

        if not wait_for_screen(in_dungeon, DUNGEON_REENTRY_SECONDS)[0]:
            break

        write_log(f"Dungeon entered again by the game | dungeon={name}")

    return runs


def open_dungeon_chests():
    """The runs' chests queue in bubbles of their own: open them like the others."""
    screenshot = capture_window(GAME_HWND)

    for dungeon in DUNGEONS.values():
        kind = dungeon["chest"]
        chest = find_template_center(screenshot, CHEST_BUBBLE_TEMPLATES[kind], CHEST_BUBBLE_KIND_THRESHOLDS[kind])

        if chest is None:
            continue

        open_queued_chests(GAME_HWND, chest[0], chest[1], kind)
        time.sleep(0.25)

        if HAS_RUNE_OF_OPENING:
            # Space opened every kind at once.
            break

        screenshot = capture_window(GAME_HWND)


def restore_portal_after_dungeons():
    """Back to the farm route's difficulty and act in the PORTAL."""
    route = get_current_route()

    if switch_right_panel("portal") is not None and select_difficulty(GAME_HWND, route["difficulty"]):
        click_act_tab_by_position(GAME_HWND, capture_window(GAME_HWND), route["chapter"])

    input_controller.rest_mouse(GAME_HWND, reason="dungeons_done")


def run_dungeons():
    """
    Look at both dungeons on the chosen difficulty and level, and run each while its box says
    "Enter". Then open the chests they gave, stash, and put the PORTAL back on the farm route.
    Returns the runs finished.
    """
    started = time.time()
    difficulties = list(DUNGEON_HARDEST_ORDER) if DUNGEON_DIFFICULTY == "hardest" else [DUNGEON_DIFFICULTY]
    runs, gates, levels = {}, {}, {}
    used_difficulty = None

    try:
        for difficulty in difficulties:
            dropdown = open_dungeon_tab(difficulty)

            if dropdown is None:
                continue

            used_difficulty = difficulty

            for dungeon in DUNGEONS:
                levels[dungeon] = set_dungeon_level(dropdown, dungeon)
                runs[dungeon] = 0

                while runs[dungeon] < DUNGEON_MAX_RUNS_EACH:
                    gate = read_dungeon_gate(dropdown, dungeon)

                    if gate is None:
                        # A hover over an inactive window opens no box; clicking the tab activates it.
                        click_window_point(
                            GAME_HWND, *dungeon_point(dropdown, DUNGEON_TAB_OFFSET_FROM_DROPDOWN),
                            label="dungeon_tab_activate", settle_seconds=0,
                        )
                        gate = read_dungeon_gate(dropdown, dungeon)

                    gates[dungeon] = gate or "unreadable"

                    if gate != "enter":
                        break

                    finished = run_dungeon(dropdown, dungeon)

                    if not finished:
                        break

                    runs[dungeon] += finished

                input_controller.rest_mouse(GAME_HWND, reason=f"dungeon_{dungeon}_done")

            break

        if sum(runs.values()):
            open_dungeon_chests()

            if blue_chest_storage_enabled():
                run_backpack_to_storage_transfer(context="dungeon")
    finally:
        restore_portal_after_dungeons()

    write_log(
        f"Dungeons done | difficulty={used_difficulty or 'not opened'} | levels={levels} | "
        f"runs={runs} | soulstones={gates}"
    )
    stats_chore(
        "dungeon",
        time.time() - started,
        difficulty=used_difficulty,
        level_choice=DUNGEON_LEVEL,
        runs=runs,
        soulstones=gates,
    )
    return sum(runs.values())


def maybe_run_dungeons():
    """
    Every DUNGEON_CHECK_MINUTES, early in a stage, look for Dungeon Soulstones and use them. A
    run restarts the stage the hero left, so it happens before that stage's boss, like a rift.
    """
    global dungeon_next_check_at, bot_state, freeze_start_time

    if (
        not DUNGEONS_ENABLED
        or bot_state != STATE_LOOK_FOR_BOSS
        or state_memory.orphan_blue_chest_first_seen != 0
        or time.time() < dungeon_next_check_at
        or time.time() - freeze_start_time > FREEZE_SECONDS_AFTER_SWITCH + DUNGEON_ENTER_WITHIN_SECONDS
    ):
        return False

    dungeon_next_check_at = time.time() + DUNGEON_CHECK_MINUTES * 60
    write_log(f"Looking for Dungeon Soulstones | next_check_in={DUNGEON_CHECK_MINUTES:.0f}min")

    if not run_dungeons():
        return False

    reset_route_detection_memory()
    bot_state = STATE_FREEZE_AFTER_SWITCH
    freeze_start_time = time.time()
    write_log("Back from the dungeons; the stage starts over. Entering freeze window.")
    return True


def maybe_cube_full_inventory(img):
    """
    Guardrail: once the chest bubbles show INVEN FULL on two looks in a row, stop waiting for
    bosses and chests and go straight to the Cube. Afterwards the stage is watched afresh, and
    the queued chests open through the usual waiting-chest recovery.
    """
    global inventory_full_seen_ticks, inventory_full_warned_at, bot_state, freeze_start_time

    if not inventory_full_shown(img):
        inventory_full_seen_ticks = 0
        return False

    inventory_full_seen_ticks += 1

    if inventory_full_seen_ticks < 2:
        return False

    if not cube_can_take_full_inventory():
        if time.time() - inventory_full_warned_at >= INVENTORY_FULL_WARN_SECONDS:
            inventory_full_warned_at = time.time()
            reason = (
                "Cube synthesis is off"
                if not AUTO_SYNTHESIS_ENABLED
                else f"the Cube found nothing to combine; next try in {cube_retry_wait_seconds():.0f}s"
            )
            write_log(f"WARNING: inventory full (INVEN FULL); chests can't open | {reason}")

        return False

    inventory_full_seen_ticks = 0
    go_straight_to_cube("inventory_full")

    if bot_state != STATE_PLAGUELANDS:
        reset_route_detection_memory()
        bot_state = STATE_FREEZE_AFTER_SWITCH
        freeze_start_time = time.time()
        write_log("Back from the Cube after a full inventory. Entering freeze window.")

    return True


def maybe_enter_shining_rift(img):
    """
    Use a stored Shining Rift in the first seconds of a stage, before its boss, so the stage
    the rift restarts has little progress to lose. The bolt must show on two looks in a row.
    """
    global shining_rift_seen_ticks

    if (
        not SHINING_RIFT_ENABLED
        or shining_rift_failures >= SHINING_RIFT_MAX_FAILURES
        or bot_state != STATE_LOOK_FOR_BOSS
        or state_memory.orphan_blue_chest_first_seen != 0
        or time.time() < shining_rift_next_try_at
        or time.time() - freeze_start_time > FREEZE_SECONDS_AFTER_SWITCH + SHINING_RIFT_ENTER_WITHIN_SECONDS
        or find_shining_rift(img) is None
    ):
        shining_rift_seen_ticks = 0
        return False

    shining_rift_seen_ticks += 1

    if shining_rift_seen_ticks < 2:
        return False

    shining_rift_seen_ticks = 0
    return enter_shining_rift()


def navigate_to_startup_route():
    """
    Enter the first planned route before normal detection is allowed.

    This prevents an old chest from the user's current screen from advancing
    the farm plan before Route 1 has actually been selected.
    """
    global bot_state, freeze_start_time, route_start_time

    route = get_current_route()

    bot_state = STATE_STARTUP_NAVIGATION
    route_start_time = time.time()
    reset_no_chest_trial_count("startup_route_navigation")
    reset_route_detection_memory()

    write_log(
        f"Startup route navigation | "
        f"target={route['difficulty']} | {route['chapter']} | {route['level']}"
    )

    success = navigate_to_current_route_if_enabled()
    stats_move(None, route, "startup", success)

    if success:
        reset_route_detection_memory()
        bot_state = STATE_FREEZE_AFTER_SWITCH
        freeze_start_time = time.time()
        write_log("Startup navigation completed. Entering freeze window.")
        return True

    if bot_state == STATE_NAVIGATION_FAILED:
        write_log("Startup navigation ended in paused navigation-failed state.")
        return False

    if record_route_navigation_failure("startup_route_navigation_failed"):
        bot_state = STATE_STARTUP_NAVIGATION
        write_log(
            f"Startup navigation failed. Will retry in "
            f"{STARTUP_NAV_RETRY_SECONDS:.0f}s and ignore chest/boss decisions until it succeeds."
        )
    return False


def repeat_current_route_after_blue_chest():
    """
    Repeat the current route after successful blue reward handling without
    advancing the route index.
    """
    global bot_state
    global freeze_start_time

    route = get_current_route()

    write_log(
        f"Repeating same route after blue chest | "
        f"route_index={current_route_index + 1}/{len(ROUTE)} | "
        f"target={route['difficulty']} | {route['chapter']} | {route['level']}"
    )

    clear_active_same_tier_substitute("repeat_same_level_after_blue_chest")
    reset_no_chest_trial_count("repeat_same_level_after_blue_chest")
    reset_route_detection_memory()
    reset_route_navigation_retries("repeat_same_level_after_blue_chest")
    reset_chapter_ambiguous_attempt_scope("repeat_same_level_after_blue_chest")

    navigation_ok = True
    time.sleep(1.0)
    navigation_ok = navigate_to_current_route_if_enabled()

    if not navigation_ok:
        if bot_state == STATE_NAVIGATION_FAILED:
            write_log("Same-level repeat navigation ended in paused navigation-failed state.")
            return False

        if record_route_navigation_failure("repeat_same_level_after_blue_chest_navigation_failed"):
            bot_state = STATE_STARTUP_NAVIGATION
            write_log(
                f"Same-level repeat navigation failed. Will retry in "
                f"{STARTUP_NAV_RETRY_SECONDS:.0f}s and ignore chest/boss decisions until it succeeds."
            )
            return False

    reset_route_detection_memory()
    bot_state = STATE_FREEZE_AFTER_SWITCH
    freeze_start_time = time.time()
    write_log(
        f"Same-level repeat armed; route index unchanged | "
        f"route_index={current_route_index + 1}/{len(ROUTE)} | "
        f"target={route['difficulty']} | {route['chapter']} | {route['level']} | "
        "entering freeze window"
    )
    return True


def advance_route(do_navigation=False, reason="unknown"):
    """
    Move to the next route.

    If do_navigation=True, visually navigate to the new route's target level
    before entering freeze.
    """
    global current_route_index, route_start_time
    global bot_state, freeze_start_time
    global current_cycle_number

    previous_index = current_route_index
    previous_route = get_current_route()
    previous_cycle = current_cycle_number

    current_route_index = (current_route_index + 1) % len(ROUTE)
    clear_active_same_tier_substitute("advance_route")

    if current_route_index == 0 and previous_index == len(ROUTE) - 1:
        current_cycle_number += 1

    next_cycle = current_cycle_number
    route_start_time = time.time()

    reset_no_chest_trial_count("advance_route")
    reset_route_detection_memory()

    route = get_current_route()
    reset_route_navigation_retries("advance_route")
    reset_chapter_ambiguous_attempt_scope("advance_route")

    log_route_advance_marker(
        previous_index,
        previous_route,
        current_route_index,
        route,
        reason,
        previous_cycle=previous_cycle,
        next_cycle=next_cycle,
    )

    if next_cycle != previous_cycle:
        log_cycle_wrap_marker(previous_cycle)

    write_log(
        f"Advanced to {route['name']} | "
        f"{route['difficulty']} | {route['chapter']} | {route['level']}"
    )

    navigation_ok = True

    if do_navigation:
        time.sleep(1.0)
        navigation_ok = navigate_to_current_route_if_enabled(
            moving_to_another_stage=route_identity(route) != route_identity(previous_route)
        )
        stats_move(previous_route, route, reason, navigation_ok)

        if not navigation_ok:
            if bot_state == STATE_NAVIGATION_FAILED:
                write_log("Route advance navigation ended in paused navigation-failed state.")
                return False

            if record_route_navigation_failure("route_advance_navigation_failed"):
                bot_state = STATE_STARTUP_NAVIGATION
                write_log(
                    "Route navigation failed after route advance. "
                    "Entering navigation retry state and ignoring detection decisions."
                )
            return False

    bot_state = STATE_FREEZE_AFTER_SWITCH
    freeze_start_time = time.time()
    reset_route_navigation_retries("advance_route_navigation_success")

    write_log("Entering freeze window.")
    return True


def draw_route_overlay(debug_img, chest_state="none"):
    """
    Draw route/state info on the OpenCV preview.
    Route switching is now event-driven, so no stay_seconds timer is needed.
    """
    route = get_current_route()

    action_text = bot_state

    lines = [
        f"Bot state: {bot_state}",
        f"Boss seen this route: {state_memory.boss_seen_this_route}",
        f"Blue drop handled: {state_memory.blue_drop_handled_this_route}",
        f"Route: {current_route_index + 1}/{len(ROUTE)} - {route['name']}",
        f"Target: {route['difficulty']} | {route['chapter']} | {route['level']}",
        f"Chest state: {chest_state}",
        f"Next action: {action_text}",
        "Keys: N=next route, R=reset route memory, V=visual nav test, Q=quit",
    ]

    x = 25
    y = 125
    line_gap = 32

    for i, line in enumerate(lines):
        yy = y + i * line_gap

        cv2.putText(
            debug_img,
            line,
            (x, yy),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.75,
            (255, 255, 255),
            3,
            cv2.LINE_AA,
        )

        cv2.putText(
            debug_img,
            line,
            (x, yy),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.75,
            (0, 0, 0),
            1,
            cv2.LINE_AA,
        )

    return debug_img

def fast_boundary_level_search(hwnd, route, level_template, threshold):
    """
    Check map boundaries quickly instead of walking through many scroll chunks.
    """
    write_log(
        f"NAV fast boundary search start | route={route['level']} | "
        f"repeat={FAST_SCROLL_REPEAT} | pause={FAST_SCROLL_PAUSE:.2f}"
    )

    for direction in ("down", "up"):
        write_log(
            f"NAV fast scroll boundary | direction={direction} | "
            f"repeat={FAST_SCROLL_REPEAT}"
        )

        scroll_ok = fast_scroll_map_boundary(
            hwnd,
            direction,
            FAST_SCROLL_REPEAT,
            route=route,
        )

        if not scroll_ok:
            write_log(f"NAV fast boundary search aborted during scroll {direction}.")
            return False

        if FAST_SCROLL_PAUSE > 0:
            time.sleep(FAST_SCROLL_PAUSE)

        current_result = try_current_visible_level(
            hwnd,
            route,
            level_template,
            threshold,
            context=f"fast_boundary_{direction}"
        )

        if current_result is not None:
            return current_result

    write_log(
        f"NAV fast boundary search failed | route={route['level']} | "
        f"repeat={FAST_SCROLL_REPEAT}"
    )
    return None


def slow_chunked_level_search(hwnd, route, level_template, threshold, search_order):
    write_log(
        f"NAV slow chunked search start | route={route['level']} | "
        f"search_order={search_order} | chunks_per_direction={MAP_SCROLL_CHUNKS_PER_DIRECTION}"
    )

    for direction in search_order:
        for chunk_index in range(MAP_SCROLL_CHUNKS_PER_DIRECTION):
            scroll_ok = scroll_map(
                hwnd,
                direction,
                repeat=MAP_SCROLL_CHUNK_REPEAT,
                route=route,
            )

            if not scroll_ok:
                write_log(f"NAV aborted during scroll {direction}.")
                return False

            current_result = try_current_visible_level(
                hwnd,
                route,
                level_template,
                threshold,
                context=f"{direction}_{chunk_index + 1}/{MAP_SCROLL_CHUNKS_PER_DIRECTION}"
            )

            if current_result is None:
                continue

            return current_result

    write_log(
        f"NAV slow chunked search failed | route={route['level']} | "
        f"search_order={search_order} | "
        f"chunks_per_direction={MAP_SCROLL_CHUNKS_PER_DIRECTION}"
    )
    return None


def find_and_click_level_by_template(hwnd, route):
    """
    Search for the target level using route-specific scroll order.

    It scrolls in chunks, detects the level text template, validates position,
    then finds/clicks the white dot to the left of the detected text.
    """
    level_template = load_template(route["level_template"])

    if level_template is None:
        write_log(f"NAV FAILED: could not load level template for {route['level']}")
        return False

    threshold = max(
        LEVEL_STRONG_ACCEPT_THRESHOLD,
        route.get("level_match_threshold", LEVEL_MATCH_THRESHOLD)
    )
    search_order = route.get("search_order", ["up", "down"])

    current_result = try_current_visible_level(
        hwnd,
        route,
        level_template,
        threshold,
        context="before_scroll"
    )

    if current_result is not None:
        return current_result

    if USE_FAST_BOUNDARY_SCROLL:
        search_result = fast_boundary_level_search(
            hwnd,
            route,
            level_template,
            threshold
        )
    else:
        search_result = slow_chunked_level_search(
            hwnd,
            route,
            level_template,
            threshold,
            search_order
        )

    if search_result is not None:
        return search_result

    write_log(
        f"NAV full scroll search failed | route={route['level']} | "
        f"mode={'fast_boundary' if USE_FAST_BOUNDARY_SCROLL else 'slow_chunked'} | "
        f"search_order={search_order}"
    )
    write_log(
        f"NAV FAILED: could not find level {route['level']} | "
        f"search_order={search_order}"
    )
    save_visual_debug_artifacts(
        capture_window(hwnd),
        reason=f"level_not_found:{route['level']}",
        roi=REGIONS["map_panel"],
        target_name=route.get("level_template", route.get("level")),
        threshold=threshold,
    )

    return False

def load_farm_plan(default_route):
    base_dir = get_base_dir()
    plan_path = get_farm_plan_path()
    config_path = get_config_path()
    runtime_mode = get_runtime_mode()

    write_log(
        "Runtime paths | "
        f"mode={runtime_mode} | "
        f"base_dir={base_dir} | "
        f"config_path={config_path} | "
        f"farm_plan_path={plan_path}"
    )

    if not plan_path.exists():
        write_log(
            f"farm_plan.json not found at resolved path: {plan_path}. "
            "Using default ROUTE fallback."
        )
        return default_route

    try:
        with plan_path.open("r", encoding="utf-8") as f:
            plan = json.load(f)

        if not plan:
            write_log(
                f"farm_plan.json is empty at resolved path: {plan_path}. "
                "Using default ROUTE fallback."
            )
            return default_route

        write_log(f"farm_plan.json loaded successfully from {plan_path}: {len(plan)} routes.")
        return plan

    except Exception as e:
        write_log(f"Failed to load farm_plan.json from {plan_path}: {e}")
        write_log("Using default ROUTE fallback.")
        return default_route

def initialize_startup_runtime():
    global ROUTE
    global startup_runtime_initialized

    if startup_runtime_initialized:
        return

    emit_config_load_messages()
    log_app_start_boundary()
    log_console_encoding_status()
    log_recognition_profile_startup()
    ROUTE = load_farm_plan(ROUTE)
    log_chest_tier_breakpoint_validation()
    log_startup_template_check()
    startup_runtime_initialized = True


def main():
    global last_manual_nav_time
    global bot_state
    global freeze_start_time
    initialize_startup_runtime()
    get_config()
    input_mode = "foreground mouse"
    log_session_start_marker(input_mode)
    log_cycle_start_marker()
    hwnd, title = find_window_by_title_keyword(WINDOW_KEYWORD)
    global GAME_HWND
    GAME_HWND = hwnd
    if hwnd is None:
        lookup_error = get_last_window_lookup_error()

        if lookup_error:
            write_log(f"Window lookup failed | keyword={WINDOW_KEYWORD} | {lookup_error}")
            safe_print(f"Window enumeration failed while looking for: {WINDOW_KEYWORD}")
            safe_print(lookup_error)
        else:
            write_log(f"Game window not found | keyword={WINDOW_KEYWORD}")
            safe_print(f"Could not find a window containing: {WINDOW_KEYWORD}")

        safe_print("Make sure TaskBarHero is open and visible, then start the bot again.")
        return

    safe_print(f"Found window: {title}")
    safe_print(f"Input mode: {input_mode}")
    safe_print(f"Preview window: {'on' if SHOW_PREVIEW else 'off'}")
    safe_print(f"Beep: {'on' if ENABLE_BEEP else 'off'}")
    safe_print(f"Navigate on start: {'on' if NAVIGATE_ON_START else 'off'}")
    safe_print(
        "Config-backed thresholds: "
        f"recognition_mode={RECOGNITION_MODE}, "
        f"chest_match={MATCH_THRESHOLD}, "
        f"chapter_tab_candidate={CHAPTER_TAB_CANDIDATE_THRESHOLD}, "
        f"chapter_match={CHAPTER_MATCH_THRESHOLD}, "
        f"difficulty={DIFFICULTY_MATCH_THRESHOLD}, "
        f"level_strong={LEVEL_STRONG_ACCEPT_THRESHOLD}, "
        f"boss_warning={BOSS_WARNING_CONFIDENCE_THRESHOLD}, "
        f"clear_match={CLEAR_MATCH_THRESHOLD}"
    )
    log_ui_coordinate_diagnostics(hwnd, title)
    stats_run_start()

    safe_print("Loading templates...")

    # Your actual template file names:
    blue_template = load_template("templates/general/chest_blue.png")
    brown_template = load_template("templates/general/chest_brown.png")
    boss_warning_template = load_template("templates/general/boss_warning_text.png")
    clear_template = load_template(CLEAR_TEMPLATE_PATH)
    act_boss_chest_template = load_template(ACT_BOSS_CHEST_TEMPLATE)
    safe_print("Templates loaded.")
    write_log(f"CLEAR template loaded | path={CLEAR_TEMPLATE_PATH}")
    safe_print()
    safe_print("Controls:")
    safe_print("  Move mouse over preview = show coordinate")
    safe_print("  Left click / Right click = print coordinate")
    safe_print("  S = save full screenshot")
    safe_print("  C = save full screenshot + all region crops")
    safe_print("  Q = quit")
    safe_print("  N = next route")
    safe_print("  R = reset route timer")
    safe_print("  V = visual nav test current route")
    safe_print()
    safe_print(f"Template match threshold: {MATCH_THRESHOLD}")
    safe_print()

    if SHOW_PREVIEW:
        cv2.namedWindow("TaskBarHero Capture", cv2.WINDOW_NORMAL)
        cv2.setMouseCallback("TaskBarHero Capture", mouse_callback)

    startup_navigation_done = not NAVIGATE_ON_START
    last_startup_nav_attempt_time = 0

    if NAVIGATE_ON_START:
        write_log(
            "Startup navigation armed. "
            "The bot will enter the first planned route before detection starts."
        )

    while True:
        current_time = time.time()

        if (
            bot_state != STATE_NAVIGATION_FAILED
            and
            not startup_navigation_done
            and current_time - last_startup_nav_attempt_time >= STARTUP_NAV_RETRY_SECONDS
        ):
            last_startup_nav_attempt_time = current_time
            startup_navigation_done = resume_plaguelands_run() or navigate_to_startup_route()
            last_startup_nav_attempt_time = time.time()
            current_time = last_startup_nav_attempt_time

        if (
            startup_navigation_done
            and bot_state == STATE_STARTUP_NAVIGATION
            and current_time - last_startup_nav_attempt_time >= STARTUP_NAV_RETRY_SECONDS
        ):
            last_startup_nav_attempt_time = current_time
            write_log("Retrying pending route navigation. Detection remains paused.")

            if navigate_to_current_route_if_enabled():
                reset_route_detection_memory()
                bot_state = STATE_FREEZE_AFTER_SWITCH
                freeze_start_time = time.time()
                write_log("Pending route navigation completed. Entering freeze window.")
            else:
                if bot_state == STATE_NAVIGATION_FAILED:
                    write_log("Pending route navigation ended in paused navigation-failed state.")
                elif record_route_navigation_failure("pending_route_navigation_failed"):
                    bot_state = STATE_STARTUP_NAVIGATION

            last_startup_nav_attempt_time = time.time()
            current_time = last_startup_nav_attempt_time

        img = capture_window(hwnd)

        visual_snapshot = collect_detection_snapshot(
            img,
            blue_template,
            brown_template,
            boss_warning_template,
            clear_template,
            act_boss_chest_template,
        )
        detections = visual_snapshot.detections
        boss_visible = visual_snapshot.boss_visible
        boss_region = visual_snapshot.boss_region
        boss_pixels = visual_snapshot.boss_pixels
        boss_conf = visual_snapshot.boss_confidence
        clear_visible = visual_snapshot.clear_visible
        clear_conf = visual_snapshot.clear_confidence

        if (
            startup_navigation_done
            and bot_state not in {STATE_STARTUP_NAVIGATION, STATE_NAVIGATION_FAILED}
        ):
            if maybe_cube_full_inventory(img):
                chest_state = bot_state
                bot_info = {
                    "state": bot_state,
                    "boss_visible": False,
                    "blue_chest_visible": False,
                    "blue_log_visible": False,
                    "message": "Inventory full: went straight to the Cube",
                }
            elif bot_state == STATE_PLAGUELANDS:
                chest_state = bot_state
                bot_info = run_plaguelands_tick(img, detections, clear_visible)
            else:
                chest_state = handle_chest_events(detections)

                bot_info = handle_bot_state(
                    img,
                    detections,
                    boss_visible,
                    boss_region,
                    boss_pixels,
                    boss_conf,
                    clear_visible,
                    clear_conf
                )
                maybe_open_non_blue_boxes_same_level(
                    detections,
                    clear_visible=clear_visible,
                )
                maybe_enter_plaguelands()
                maybe_enter_shining_rift(img)
                maybe_run_dungeons()
        else:
            chest_state = bot_state
            bot_info = {
                "state": bot_state,
                "boss_visible": False,
                "blue_chest_visible": False,
                "blue_log_visible": False,
                "message": (
                    "Navigation failed; bot paused"
                    if bot_state == STATE_NAVIGATION_FAILED
                    else "Waiting for route navigation"
                )
            }

        maybe_log_heartbeat(current_time, bot_info)
        maybe_write_stats_summary(img, current_time)
        print_bot_status_on_change(bot_info)

        debug_img = draw_regions(img)
        debug_img = draw_detections(debug_img, detections)
        debug_img = draw_route_overlay(debug_img, chest_state)

        if SHOW_PREVIEW:
            cv2.imshow("TaskBarHero Capture", debug_img)
            key = cv2.waitKey(100) & 0xFF
        else:
            key = 255
            time.sleep(0.1)

        if key == ord("s"):
            maybe_save_debug_screenshot(
                img,
                folder="debug_screenshots/full",
                prefix="full"
            )
    
        elif key == ord("c"):
            save_all_regions(img)

        elif key == ord("q"):
            break
        elif key == ord("n"):
            advance_route(do_navigation=False, reason="manual_next")
            write_log("Manual route advance triggered.")
        elif key == ord("r"):
            reset_no_chest_trial_count("manual_route_reset")
            reset_route_detection_memory()
            write_log("Manual reset route detection memory.")
        elif key == ord("v"):
            if current_time - last_manual_nav_time >= MANUAL_NAV_COOLDOWN_SECONDS:
                last_manual_nav_time = current_time
                route = get_current_route()
                write_log(
                    f"Manual FULL nav test for {route['name']} | "
                    f"{route['difficulty']} | {route['chapter']} | {route['level']}"
                )
                if navigate_to_current_route_if_enabled(activate_boss_gate=True):
                    startup_navigation_done = True

    if SHOW_PREVIEW:
        cv2.destroyAllWindows()


EMERGENCY_KEY_POLL_SECONDS = 0.05


def start_emergency_key_watch():
    """
    Stop the bot as soon as the emergency stop hotkey is held, by watching the
    keyboard from the bot process itself. The GUI's hotkey only reaches the
    window that registered it, so this also works when another program or a
    second MAA window owns Ctrl + Shift + F12.
    """
    if not config_bool("emergency_hotkey_enabled", True):
        return

    names, key_vk, display = get_emergency_hotkey()

    if key_vk is None:
        write_log(f"Emergency key watch not started: unsupported key in {display}")
        return

    key_groups = [EMERGENCY_HOTKEY_MODIFIERS[name][1] for name in names] + [(key_vk,)]

    def watch():
        while True:
            if all(
                any(win32api.GetAsyncKeyState(code) & 0x8000 for code in group)
                for group in key_groups
            ):
                write_log(f"EMERGENCY STOP: {display} pressed; the bot stops now.")
                os._exit(EMERGENCY_STOP_EXIT_CODE)

            time.sleep(EMERGENCY_KEY_POLL_SECONDS)

    threading.Thread(target=watch, name="MAA-TBH-emergency-key-watch", daemon=True).start()
    write_log(f"Emergency key watch started | hotkey={display}")


def run_main_with_fatal_logging():
    if not acquire_instance_lock(BOT_LOCK_NAME):
        write_log("Another bot is already running; this copy exits without touching the game.")
        sys.exit(1)

    archive_detail_log(LOG_FILE, get_base_dir() / LOGS_FOLDER_NAME)
    start_emergency_key_watch()

    try:
        main()
    except Exception:
        write_log(
            "FATAL EXCEPTION in bot entry path\n"
            f"{traceback.format_exc()}"
        )
        raise
