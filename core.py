# ==============================================================================
# CODE BLOCK 1 OF 18: IMPORTS, PYGAME INITIALIZATION & RUNTIME PATH SETUP
# ==============================================================================
import pygame, ctypes, time, sys, os, random, configparser, json

pygame.init()
pygame.font.init()

try:
    if getattr(sys, 'frozen', False): s_dir = os.path.dirname(sys.executable)
    else: s_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(s_dir)
except Exception: pass

BACKGROUND_PRESETS = [(255, 0, 255), (0, 255, 0), (0, 0, 255), (15, 15, 15)]
DEFAULT_WIDTH, DEFAULT_HEIGHT = 1400, 1119
# ==============================================================================
# CODE BLOCK 2 OF 18: DISPLAY, UI FONTS, TEXT CACHES & DEFAULT LAYOUT
# ==============================================================================
win_flags = pygame.HWSURFACE | pygame.DOUBLEBUF | pygame.RESIZABLE
screen = pygame.display.set_mode((DEFAULT_WIDTH, DEFAULT_HEIGHT), win_flags)
pygame.display.set_caption("Mr. Moo Unified Stream Engine")
clock = pygame.time.Clock()
ui_font = pygame.font.SysFont("arial", 15)
ui_bold_font = pygame.font.SysFont("arial", 15, bold=True)
ui_text_cache = {}
slider_value_cache = {}

def get_ui_text(text, bold=False):
    key = (bold, text)
    if key not in ui_text_cache:
        if len(ui_text_cache) >= 128: ui_text_cache.pop(next(iter(ui_text_cache)))
        font = ui_bold_font if bold else ui_font
        ui_text_cache[key] = font.render(text, True, (255, 255, 255))
    return ui_text_cache[key]

def get_slider_bounds(key):
    if key == 'kbm_afk_delay':
        return 10, 300
    if 'rotation' in key:
        return -180, 180
    if 'scale' in key:
        return -100, 100
    return -800, 800

def get_asset_scale_factor(scale_adjustment):
    return max(0.0, (100 + scale_adjustment) / 100.0)

def convert_legacy_asset_scale(value):
    try:
        legacy_scale = int(value)
    except (TypeError, ValueError):
        return 0
    adjustment = legacy_scale - 100 if legacy_scale > 0 else 0
    return max(-100, min(adjustment, 100))

def convert_legacy_y_offsets(layout_values, profile_groups, outfits):
    def reverse(value):
        try:
            return -int(value)
        except (TypeError, ValueError):
            return 0

    for key in (
        'avatar_offset_y', 'peri_offset_y', 'hands_offset_y',
        'hat_offset_y', 'acc_offset_y',
    ):
        layout_values[key] = reverse(layout_values[key])
    for profiles in profile_groups:
        for profile in profiles.values():
            profile['y'] = reverse(profile.get('y', 0))
    for outfit in outfits.values():
        for kind in ('hat', 'accessory'):
            item = outfit.get(kind)
            if isinstance(item, dict):
                item['y'] = reverse(item.get('y', 0))

def resource_path(relative_path): return os.path.abspath(relative_path)

layout = {
    'avatar_offset_x': 0, 'avatar_offset_y': 0, 'avatar_scale': 0,  
    'mirror_avatar': False,
    'peri_offset_x': 0, 'peri_offset_y': 0, 'peri_scale': 0, 'peri_rotation': 0,  
    'mirror_peri': False, 'peri_layer': 'normal',
    'hat_offset_x': 0, 'hat_offset_y': 0, 'hat_scale': 0, 'hat_rotation': 0,  
    'mirror_hat': False, 'hat_layer': 'normal',
    'acc_offset_x': 0, 'acc_offset_y': 0, 'acc_scale': 0, 'acc_rotation': 0, 
    'mirror_acc': False, 'acc_layer': 'normal',
    'hands_offset_x': 0, 'hands_offset_y': 0, 'hands_scale': 0,
    'mirror_hands': False,
    'hud_visible': True, 'toggle_hat': False, 'toggle_acc': False, 
    'toggle_peri': True, 'toggle_force_afk': False, 
    'kbm_afk_delay': 120, 'active_bg_index': 0,
    'avatar_skin_mode': 'BASE'
}
ASSET_LAYERS = ('behind', 'normal', 'front')

def normalize_asset_layer(value):
    value = str(value).strip().casefold()
    return value if value in ASSET_LAYERS else 'normal'
selected_avatar_skin_mode = layout['avatar_skin_mode']
active_preset_kind, active_preset_name = 'COSTUME', layout['avatar_skin_mode']
selected_preset_kind, selected_preset_name = active_preset_kind, active_preset_name
# ==============================================================================
# CODE BLOCK 3 OF 18: SLIDER KEYS, LAYER BASES & ASSET/PROFILE STATE
# ==============================================================================
SLIDER_KEYS = [
    'avatar_offset_x', 'avatar_offset_y', 'avatar_scale', 'peri_offset_x', 'peri_offset_y', 
    'peri_scale', 'peri_rotation', 'hands_offset_x', 'hands_offset_y', 'hands_scale',
    'hat_offset_x', 'hat_offset_y', 'hat_scale', 'hat_rotation', 'acc_offset_x', 'acc_offset_y', 
    'acc_scale', 'acc_rotation', 'kbm_afk_delay'
]
MIRROR_SLIDER_KEYS = {
    'avatar_scale': 'mirror_avatar',
    'peri_scale': 'mirror_peri',
    'hands_scale': 'mirror_hands',
    'hat_scale': 'mirror_hat',
    'acc_scale': 'mirror_acc',
}

GLOBAL_BASES = {
    'avatar_offset_x': 632, 'avatar_offset_y': 290, 'avatar_scale': 101,
    'peri_offset_x': 0,   'peri_offset_y': 0,   'peri_scale': 0,   'peri_rotation': 0, 
    'hands_offset_x': 0,   'hands_offset_y': 0,   'hands_scale': 100,
    'hat_offset_x': 0,    'hat_offset_y': 0,    'hat_scale': 0,    'hat_rotation': 0,
    'acc_offset_x': 0,    'acc_offset_y': 0,    'acc_scale': 0,    'acc_rotation': 0
}

hat_profiles, acc_profiles, peri_profiles = {}, {}, {}
saved_outfits = {}
discovered_hat_paths, discovered_acc_paths, discovered_cos_paths, discovered_peri_paths = [], [], [], []
current_hat_index, current_acc_index, current_peri_index = 0, 0, 0
last_saved_hat_name, last_saved_acc_name, last_saved_peri_name = "DEFAULT", "DEFAULT", "DEFAULT"
dragging_target, CONFIG_FILE = None, os.path.join(s_dir, "settings.ini")

control_state = {
    'current_width': DEFAULT_WIDTH,
    'current_height': DEFAULT_HEIGHT,
    'active_text_field': None,
    'text_buffer': "",
    'outfit_name_prompt': False,
    'outfit_name_buffer': "",
    'outfit_message': "",
    'outfit_message_until': 0.0,
    'dropdown': None,
    'dropdown_scroll': 0,
}
# ==============================================================================
# CODE BLOCK 4 OF 18: ASSET DISCOVERY & ACTIVE ASSET NAME HELPERS
# ==============================================================================
def scan_external_assets():
    global discovered_hat_paths, discovered_acc_paths, discovered_cos_paths, discovered_peri_paths
    global current_hat_index, current_acc_index, current_peri_index
    hat_dir = os.path.join("assets", "hats")
    acc_dir = os.path.join("assets", "accessories")
    cos_dir = os.path.join("assets", "costumes")
    per_dir = os.path.join("assets", "peripherals")
    
    for d in [hat_dir, acc_dir, cos_dir, per_dir]:
        os.makedirs(d, exist_ok=True)

    def active_name(paths, index):
        if 0 <= index < len(paths):
            return os.path.splitext(os.path.basename(paths[index]))[0].casefold()
        return None

    previous_names = (
        active_name(discovered_hat_paths, current_hat_index),
        active_name(discovered_acc_paths, current_acc_index),
        active_name(discovered_peri_paths, current_peri_index),
    )
    previous_indices = (current_hat_index, current_acc_index, current_peri_index)

    def png_files(directory):
        return [
            os.path.join(directory, name)
            for name in sorted(os.listdir(directory), key=str.casefold)
            if name.casefold().endswith(".png")
            and os.path.isfile(os.path.join(directory, name))
        ]

    discovered_hat_paths = png_files(hat_dir)
    discovered_acc_paths = png_files(acc_dir)
    discovered_peri_paths = png_files(per_dir)

    def active_index(paths, previous_name, previous_index):
        for index, path in enumerate(paths):
            if os.path.splitext(os.path.basename(path))[0].casefold() == previous_name:
                return index
        return max(0, min(previous_index, len(paths) - 1)) if paths else 0

    current_hat_index = active_index(discovered_hat_paths, previous_names[0], previous_indices[0])
    current_acc_index = active_index(discovered_acc_paths, previous_names[1], previous_indices[1])
    current_peri_index = active_index(discovered_peri_paths, previous_names[2], previous_indices[2])
    
    discovered_cos_paths = []
    if os.path.exists(cos_dir):
        for item in sorted(os.listdir(cos_dir)):
            fp = os.path.join(cos_dir, item)
            if os.path.isdir(fp):
                discovered_cos_paths.append(item.upper())
    if not discovered_cos_paths:
        discovered_cos_paths = ['BASE', 'ZOMBIE', 'GHOST', 'PIRATE', 'DAPPER']

scan_external_assets()

def get_active_hat_filename(): return os.path.splitext(os.path.basename(discovered_hat_paths[current_hat_index]))[0] if discovered_hat_paths and 0 <= current_hat_index < len(discovered_hat_paths) else "default"
def get_active_acc_filename(): return os.path.splitext(os.path.basename(discovered_acc_paths[current_acc_index]))[0] if discovered_acc_paths and 0 <= current_acc_index < len(discovered_acc_paths) else "default"
def get_active_peri_filename(): return os.path.splitext(os.path.basename(discovered_peri_paths[current_peri_index]))[0] if discovered_peri_paths and 0 <= current_peri_index < len(discovered_peri_paths) else "default"
# ==============================================================================
# CODE BLOCK 5 OF 18: LOAD SETTINGS, ASSET PROFILES & SAVED OUTFITS FROM INI
# ==============================================================================
def load_saved_layout():
    global layout_dirty
    global current_hat_index, current_acc_index, current_peri_index
    global last_saved_hat_name, last_saved_acc_name, last_saved_peri_name
    global active_preset_kind, active_preset_name, saved_outfits
    scale_adjustment_version = 0
    offset_direction_version = 0
    config = configparser.ConfigParser()
    if not os.path.exists(CONFIG_FILE): return
    try:
        config.read(CONFIG_FILE, encoding='utf-8')
        if 'HUD' in config:
            h = config['HUD']
            layout['hud_visible'] = h.getboolean('hud_visible', fallback=True)
            layout['active_bg_index'] = h.getint('active_bg_index', fallback=0) % len(BACKGROUND_PRESETS)
            layout['kbm_afk_delay'] = h.getint('kbm_afk_delay', fallback=120)
            layout['toggle_peri'] = h.getboolean('toggle_peri', fallback=True)
            layout['toggle_force_afk'] = h.getboolean('toggle_force_afk', fallback=False)
            layout['avatar_skin_mode'] = h.get('avatar_skin_mode', fallback='BASE').upper()
            active_preset_kind = h.get('active_preset_kind', fallback='COSTUME').upper()
            active_preset_name = h.get('active_preset_name', fallback=layout['avatar_skin_mode'])
            scale_adjustment_version = h.getint('scale_adjustment_version', fallback=0)
            offset_direction_version = h.getint('offset_direction_version', fallback=0)
        if 'SAVED_OUTFITS' in config:
            try:
                loaded_outfits = json.loads(config['SAVED_OUTFITS'].get('outfits', fallback='{}'))
                if isinstance(loaded_outfits, dict):
                    saved_outfits = {
                        name: outfit
                        for name, outfit in loaded_outfits.items()
                        if isinstance(name, str) and name.strip() and isinstance(outfit, dict)
                    }
            except json.JSONDecodeError as exc:
                print(f"Could not load saved outfits from {CONFIG_FILE}: {exc}")
        if 'AVATAR' in config:
            for v in ['offset_x', 'offset_y', 'scale']: layout['avatar_' + v] = config['AVATAR'].getint('avatar_' + v, fallback=0)
            layout['mirror_avatar'] = config['AVATAR'].getboolean('mirror_x', fallback=False)
        if 'PERIPHERALS' in config:
            for v in ['offset_x', 'offset_y', 'scale', 'rotation']: layout['peri_' + v] = config['PERIPHERALS'].getint('peri_' + v, fallback=0)
            layout['mirror_peri'] = config['PERIPHERALS'].getboolean('mirror_x', fallback=False)
            layout['peri_layer'] = normalize_asset_layer(config['PERIPHERALS'].get('layer', fallback='normal'))
            last_saved_peri_name = config['PERIPHERALS'].get('last_active_peripheral', fallback='DEFAULT').upper()
        if 'HANDS' in config:
            for v in ['offset_x', 'offset_y', 'scale']: layout['hands_' + v] = config['HANDS'].getint('hands_' + v, fallback=0)
            layout['mirror_hands'] = config['HANDS'].getboolean('mirror_x', fallback=False)
        if 'HAT' in config:
            layout['toggle_hat'] = config['HAT'].getboolean('toggle_hat', fallback=False)
            for v in ['offset_x', 'offset_y', 'scale', 'rotation']: layout['hat_' + v] = config['HAT'].getint('hat_' + v, fallback=0)
            layout['mirror_hat'] = config['HAT'].getboolean('mirror_x', fallback=False)
            layout['hat_layer'] = normalize_asset_layer(config['HAT'].get('layer', fallback='normal'))
            last_saved_hat_name = config['HAT'].get('last_active_hat', fallback='DEFAULT').upper()
        if 'ACCESSORY' in config:
            layout['toggle_acc'] = config['ACCESSORY'].getboolean('toggle_acc', fallback=False)
            for v in ['offset_x', 'offset_y', 'scale', 'rotation']: layout['acc_' + v] = config['ACCESSORY'].getint('acc_' + v, fallback=0)
            layout['mirror_acc'] = config['ACCESSORY'].getboolean('mirror_x', fallback=False)
            layout['acc_layer'] = normalize_asset_layer(config['ACCESSORY'].get('layer', fallback='normal'))
            last_saved_acc_name = config['ACCESSORY'].get('last_active_acc', fallback='DEFAULT').upper()
            
        for sec in config.sections():
            if sec.startswith("PROFILE_HAT_"):
                h_item = sec.replace("PROFILE_HAT_", "")
                hat_profiles[h_item] = {k: int(config[sec][k]) for k in ['x', 'y', 'scale', 'rotation']}
                hat_profiles[h_item]['mirror_x'] = config[sec].getboolean('mirror_x', fallback=False)
            elif sec.startswith("PROFILE_ACC_"):
                a_item = sec.replace("PROFILE_ACC_", "")
                acc_profiles[a_item] = {k: int(config[sec][k]) for k in ['x', 'y', 'scale', 'rotation']}
                acc_profiles[a_item]['mirror_x'] = config[sec].getboolean('mirror_x', fallback=False)
            elif sec.startswith("PROFILE_PER_"):
                p_item = sec.replace("PROFILE_PER_", "")
                peri_profiles[p_item] = {k: int(config[sec][k]) for k in ['x', 'y', 'scale', 'rotation']}
                peri_profiles[p_item]['mirror_x'] = config[sec].getboolean('mirror_x', fallback=False)
    except Exception: pass

    if scale_adjustment_version < 1:
        for key in ('hat_scale', 'acc_scale', 'peri_scale'):
            layout[key] = convert_legacy_asset_scale(layout[key])
        for profiles in (hat_profiles, acc_profiles, peri_profiles):
            for profile in profiles.values():
                profile['scale'] = convert_legacy_asset_scale(profile.get('scale', 0))
        for outfit in saved_outfits.values():
            for kind in ('hat', 'accessory'):
                item = outfit.get(kind)
                if isinstance(item, dict):
                    item['scale'] = convert_legacy_asset_scale(item.get('scale', 0))
        layout_dirty = True
        save_layout_debounce()

    if offset_direction_version < 1:
        convert_legacy_y_offsets(
            layout, (hat_profiles, acc_profiles, peri_profiles), saved_outfits
        )
        layout_dirty = True
        save_layout_debounce()

    repaired_profiles = False
    for profiles in (hat_profiles, acc_profiles):
        for profile in profiles.values():
            for axis in ('x', 'y'):
                if not -800 <= profile[axis] <= 800:
                    profile[axis] = 0
                    repaired_profiles = True
    if repaired_profiles:
        layout_dirty = True
        save_layout_debounce()
    
    for idx, path in enumerate(discovered_hat_paths):
        if os.path.splitext(os.path.basename(path))[0].upper() == last_saved_hat_name: current_hat_index = idx; break
    for idx, path in enumerate(discovered_acc_paths):
        if os.path.splitext(os.path.basename(path))[0].upper() == last_saved_acc_name: current_acc_index = idx; break
    for idx, path in enumerate(discovered_peri_paths):
        if os.path.splitext(os.path.basename(path))[0].upper() == last_saved_peri_name: current_peri_index = idx; break
# ==============================================================================
# CODE BLOCK 6 OF 18: APPLY ACTIVE HAT, ACCESSORY & PERIPHERAL PROFILES
# ==============================================================================
def apply_asset_profile(prefix, asset_name, profiles):
    profile = profiles.get(asset_name.upper(), {})
    for field in ('x', 'y', 'scale', 'rotation'):
        layout_key = (
            f'{prefix}_offset_{field}'
            if field in ('x', 'y')
            else f'{prefix}_{field}'
        )
        layout[layout_key] = profile.get(field, GLOBAL_BASES[layout_key])
    layout[f'mirror_{prefix}'] = profile.get('mirror_x', False)


def apply_active_hat_profile():
    apply_asset_profile('hat', get_active_hat_filename(), hat_profiles)

def apply_active_acc_profile():
    apply_asset_profile('acc', get_active_acc_filename(), acc_profiles)

def apply_active_peri_profile():
    apply_asset_profile('peri', get_active_peri_filename(), peri_profiles)

def switch_peripheral_for_input(asset_name):
    global current_peri_index
    active_name = get_active_peri_filename().casefold()
    target_name = asset_name.casefold()
    if active_name not in ('kbm', 'controller') or active_name == target_name:
        return

    target_index = find_asset_index(discovered_peri_paths, target_name)
    if target_index is None:
        return

    peri_profiles[active_name.upper()] = get_asset_profile('peri')
    current_peri_index = target_index
    apply_active_peri_profile()
    reload_active_assets()
    save_current_layout()

def get_asset_profile(prefix):
    return {
        "x": layout[f'{prefix}_offset_x'],
        "y": layout[f'{prefix}_offset_y'],
        "scale": layout[f'{prefix}_scale'],
        "rotation": layout.get(f'{prefix}_rotation', 0),
        "mirror_x": bool(layout[f'mirror_{prefix}']),
    }

# ==============================================================================
# CODE BLOCK 7 OF 18: DEBOUNCED SETTINGS PERSISTENCE & RUNTIME INPUT/AFK STATE
# ==============================================================================
layout_dirty = False
last_save_time = 0

def save_layout_debounce():
    global last_save_time
    last_save_time = time.time()

def save_current_layout():
    global layout_dirty
    layout_dirty = True
    save_layout_debounce()

def perform_actual_save():
    global layout_dirty, last_save_time
    if not layout_dirty: return
    config = configparser.ConfigParser()
    h_n, a_n, p_n = get_active_hat_filename(), get_active_acc_filename(), get_active_peri_filename()
    hat_profiles[h_n.upper()] = get_asset_profile('hat')
    acc_profiles[a_n.upper()] = get_asset_profile('acc')
    peri_profiles[p_n.upper()] = get_asset_profile('peri')
    try:
        config['HUD'] = {
            'hud_visible': str(layout['hud_visible']),
            'active_bg_index': str(layout['active_bg_index']),
            'kbm_afk_delay': str(layout['kbm_afk_delay']),
            'toggle_peri': str(layout['toggle_peri']),
            'toggle_force_afk': str(layout['toggle_force_afk']),
            'avatar_skin_mode': str(selected_avatar_skin_mode),
            'active_preset_kind': selected_preset_kind,
            'active_preset_name': selected_preset_name,
            'scale_adjustment_version': '1',
            'offset_direction_version': '1',
        }
        config['SAVED_OUTFITS'] = {'outfits': json.dumps(saved_outfits)}
        config['AVATAR'] = {**{k: str(layout[k]) for k in ['avatar_offset_x', 'avatar_offset_y', 'avatar_scale']}, 'mirror_x': str(layout['mirror_avatar'])}
        config['PERIPHERALS'] = {**{k: str(layout[k]) for k in ['peri_offset_x', 'peri_offset_y', 'peri_scale', 'peri_rotation']}, 'mirror_x': str(layout['mirror_peri']), 'layer': normalize_asset_layer(layout['peri_layer']), 'last_active_peripheral': p_n}
        config['HANDS'] = {**{k: str(layout[k]) for k in ['hands_offset_x', 'hands_offset_y', 'hands_scale']}, 'mirror_x': str(layout['mirror_hands'])}
        config['HAT'] = {**{k: str(layout[k]) for k in ['toggle_hat', 'hat_offset_x', 'hat_offset_y', 'hat_scale', 'hat_rotation']}, 'mirror_x': str(layout['mirror_hat']), 'layer': normalize_asset_layer(layout['hat_layer']), 'last_active_hat': h_n}
        config['ACCESSORY'] = {**{k: str(layout[k]) for k in ['toggle_acc', 'acc_offset_x', 'acc_offset_y', 'acc_scale', 'acc_rotation']}, 'mirror_x': str(layout['mirror_acc']), 'layer': normalize_asset_layer(layout['acc_layer']), 'last_active_acc': a_n}
        for h, c in hat_profiles.items(): config[f"PROFILE_HAT_{h}"] = {k: str(v) for k, v in c.items()}
        for a, c in acc_profiles.items(): config[f"PROFILE_ACC_{a}"] = {k: str(v) for k, v in c.items()}
        for pe, c in peri_profiles.items(): config[f"PROFILE_PER_{pe}"] = {k: str(v) for k, v in c.items()}
        temporary_file = CONFIG_FILE + ".tmp"
        with open(temporary_file, "w", encoding='utf-8') as f:
            config.write(f)
        os.replace(temporary_file, CONFIG_FILE)
    except Exception as exc:
        last_save_time = time.time()
        print(f"Could not save settings to {CONFIG_FILE}: {exc}")
        return
    layout_dirty = False

state = {
    'last_keyboard_activity_time': time.time(),
    'current_arm_state': 'left', 'last_scanned_keys': [False] * 512, 'prev_mouse_down': False,
    'kbm_keyboard_side': 'r', 'kbm_last_keypress_time': 0.0,
    'kbm_keys_down': False, 'kbm_mouse_tap_until': 0.0,
    'kbm_mouse_pending_until': 0.0, 'kbm_mouse_cooldown_until': 0.0,
    'wall_tap_until': 0.0, 'wall_tap_return_arm_state': None,
    'wall_tap_kbm_pose': None, 'kbm_wall_tap_next_pose': 'left_raised',
    'guitar_tap_side': None,
    'guitar_last_input_time': 0.0, 'guitar_tap_start_strength': 0.0,
    'eyes_open': True, 'blink_ends_at': 0.0, 'is_double_blinking': False, 'is_bouncing': False, 'bounce_vx': 4, 'bounce_vy': 4, 'bounce_x_shifted': 0, 'bounce_y_shifted': 0,
    'prev_wButtons': 0, 'prev_bLeftTrigger': 0, 'prev_bRightTrigger': 0, 'prev_lx_state': False, 'prev_ly_state': False, 'prev_rx_state': False, 'prev_ry_state': False
}
afk_outfit_snapshot = None
# ==============================================================================
# CODE BLOCK 8 OF 18: CONTROLLER, RENDER CACHE & AVATAR/ASSET LOADING
# ==============================================================================
class XINPUT_BUTTONS(ctypes.Structure):
    _fields_ = [("wButtons", ctypes.c_ushort), ("bLeftTrigger", ctypes.c_ubyte), ("bRightTrigger", ctypes.c_ubyte), ("sThumbLX", ctypes.c_short), ("sThumbLY", ctypes.c_short), ("sThumbRX", ctypes.c_short), ("sThumbRY", ctypes.c_short)]
class XINPUT_STATE(ctypes.Structure):
    _fields_ = [("dwPacketNumber", ctypes.c_ulong), ("Gamepad", XINPUT_BUTTONS)]

try: xinput = ctypes.windll.xinput1_4
except Exception: xinput = None
user32 = ctypes.windll.user32

CORE_FILES = ['type_l_open', 'type_l_close', 'type_r_open', 'type_r_close']
HAND_FILES = ['hands_l_open', 'hands_l_close', 'hands_r_open', 'hands_r_close']
KBM_POSE_FILES = ('base_open', 'base_close', 'lift_open', 'lift_close')
GUITAR_TAP_POSES = {
    'right': {'open': 'left_raised', 'close': 'base_close'},
    'left': {'open': 'lift_open', 'close': 'lift_close'},
}
GUITAR_REST_POSES = {
    'right': {'open': 'base_open', 'close': 'base_close'},
    'left': {'open': 'base_open', 'close': 'base_close'},
}
XINPUT_DPAD_UP = 0x0001
XINPUT_DPAD_DOWN = 0x0002
XINPUT_LEFT_SHOULDER = 0x0100
XINPUT_BUTTON_A = 0x1000
XINPUT_BUTTON_B = 0x2000
XINPUT_BUTTON_X = 0x4000
XINPUT_BUTTON_Y = 0x8000
GUITAR_RIGHT_TAP_BUTTONS = XINPUT_DPAD_UP | XINPUT_DPAD_DOWN
GUITAR_LEFT_TAP_BUTTONS = (
    XINPUT_LEFT_SHOULDER
    | XINPUT_BUTTON_A
    | XINPUT_BUTTON_B
    | XINPUT_BUTTON_X
    | XINPUT_BUTTON_Y
)
KBM_BASE_COSTUMES = {'base', 'pirate', 'dapper', 'pinky', 'ponky'}
KBM_KEYBOARD_ACTIVE_SECONDS = 0.45
GUITAR_TAP_ATTACK_SECONDS = 0.035
GUITAR_TAP_HOLD_SECONDS = 0.015
GUITAR_TAP_RETURN_SECONDS = 0.070
KBM_KEYBOARD_QUIET_SECONDS = 0.20
KBM_MOUSE_TAP_SECONDS = 0.16
KBM_MOUSE_COOLDOWN_SECONDS = 0.45
KBM_MOUSE_PENDING_SECONDS = 1.0
images = {}
avatar_frame_anchors = {}
kbm_pose_frames_active = False
render_cache = {}

def get_guitar_tap_strength(now_time):
    elapsed = max(0.0, now_time - state['guitar_last_input_time'])
    start_strength = state['guitar_tap_start_strength']

    def ease_in_out(progress):
        return progress * progress * (3 - 2 * progress)

    if elapsed < GUITAR_TAP_ATTACK_SECONDS:
        progress = elapsed / GUITAR_TAP_ATTACK_SECONDS
        return start_strength + (1 - start_strength) * ease_in_out(progress)
    if elapsed < GUITAR_TAP_ATTACK_SECONDS + GUITAR_TAP_HOLD_SECONDS:
        return 1.0
    progress = min(
        1.0,
        (elapsed - GUITAR_TAP_ATTACK_SECONDS - GUITAR_TAP_HOLD_SECONDS)
        / GUITAR_TAP_RETURN_SECONDS,
    )
    return 1.0 - ease_in_out(progress)

def get_cached_surface(surf, w, h, angle=0, flip_x=False):
    if not surf: return None
    w, h = max(1, int(w)), max(1, int(h))
    angle = int(angle)
    flip_x = bool(flip_x)
    key = (id(surf), w, h, angle, flip_x)
    if key in render_cache: return render_cache[key]
    if len(render_cache) >= 256: render_cache.pop(next(iter(render_cache)))
    rs = pygame.transform.smoothscale(surf, (w, h))
    if flip_x: rs = pygame.transform.flip(rs, True, False)
    if angle != 0: rs = pygame.transform.rotate(rs, angle)
    render_cache[key] = rs
    return rs

live_hat_surface, live_acc_surface, live_peri_surface = None, None, None

def load_avatar_skin_assets():
    global images, avatar_frame_anchors, kbm_pose_frames_active
    render_cache.clear()
    current_folder_name = layout['avatar_skin_mode'].lower()
    kbm_pose_frames_active = False
    for frame_name in KBM_POSE_FILES + ('left_raised',):
        images.pop(frame_name, None)
    
    if current_folder_name in ['pirate', 'dapper', 'pinky', 'ponky']:
        skin_folder = "assets/costumes/base"
    else:
        skin_folder = f"assets/costumes/{current_folder_name}"
    
    if not os.path.exists(skin_folder):
        skin_folder = "assets/costumes/base"
        if not os.path.exists(skin_folder): os.makedirs(skin_folder)
    
    uses_base_kbm_frames = current_folder_name in KBM_BASE_COSTUMES
    frame_folder = "assets/frames" if uses_base_kbm_frames else skin_folder
    for k in CORE_FILES:
        target_file = resource_path(f"{frame_folder}/{k}.png")
        if not os.path.exists(target_file):
            target_file = resource_path(f"{skin_folder}/{k}.png")
        if not os.path.exists(target_file):
            target_file = resource_path(f"assets/frames/{k}.png")
        if os.path.exists(target_file):
            try: images[k] = pygame.image.load(target_file).convert_alpha()
            except Exception: images[k] = pygame.Surface((10, 10), pygame.SRCALPHA)
        else:
            fallback = resource_path(f"assets/costumes/base/{k}.png")
            try: images[k] = pygame.image.load(fallback).convert_alpha() if os.path.exists(fallback) else pygame.Surface((10, 10), pygame.SRCALPHA)
            except Exception: images[k] = pygame.Surface((10, 10), pygame.SRCALPHA)

    if uses_base_kbm_frames:
        missing_frames = []
        for frame_name in KBM_POSE_FILES:
            target_file = resource_path(f"assets/frames/{frame_name}.png")
            if not os.path.exists(target_file):
                missing_frames.append(frame_name)
                continue
            try:
                images[frame_name] = pygame.image.load(target_file).convert_alpha()
            except (OSError, pygame.error) as exc:
                print(f"Could not load KBM pose frame '{target_file}': {exc}")
                missing_frames.append(frame_name)
        if missing_frames:
            for frame_name in KBM_POSE_FILES:
                images.pop(frame_name, None)
            print("KBM pose animation unavailable; missing or unreadable frames: " + ", ".join(missing_frames))
        else:
            kbm_pose_frames_active = True
            wall_tap_path = resource_path("assets/frames/left_raised.png")
            if os.path.exists(wall_tap_path):
                try:
                    images['left_raised'] = pygame.image.load(wall_tap_path).convert_alpha()
                except (OSError, pygame.error) as exc:
                    print(f"Could not load KBM wall-tap pose '{wall_tap_path}': {exc}")

    avatar_frame_anchors = {}
    for frame_name in CORE_FILES + list(KBM_POSE_FILES) + ['left_raised']:
        frame_surface = images.get(frame_name)
        if frame_surface is None:
            continue
        frame_width, frame_height = frame_surface.get_size()
        # Ignore animated arms and use the upper-head silhouette's center as a stable overlay anchor.
        anchor_region = pygame.Rect(
            round(frame_width * 0.25),
            round(frame_height * 0.268),
            round(frame_width * 0.536),
            round(frame_height * 0.268),
        ).clip(frame_surface.get_rect())
        alpha_region = pygame.surfarray.array_alpha(frame_surface)[
            anchor_region.left:anchor_region.right,
            anchor_region.top:anchor_region.bottom,
        ]
        total_alpha = int(alpha_region.sum())
        if total_alpha:
            alpha_by_column = alpha_region.sum(axis=1)
            alpha_by_row = alpha_region.sum(axis=0)
            anchor_x = sum(
                (anchor_region.left + offset) * int(alpha)
                for offset, alpha in enumerate(alpha_by_column)
            ) / total_alpha
            anchor_y = sum(
                (anchor_region.top + offset) * int(alpha)
                for offset, alpha in enumerate(alpha_by_row)
            ) / total_alpha
            avatar_frame_anchors[frame_name] = (
                anchor_x,
                anchor_y,
                frame_width,
                frame_height,
            )

    hand_folder = f"{skin_folder}/hands"
    for h in HAND_FILES:
        target_path = resource_path(f"{hand_folder}/{h}.png")
        if not os.path.exists(target_path):
            target_path = resource_path(f"{skin_folder}/{h}.png")
        if not os.path.exists(target_path):
            target_path = resource_path(f"assets/costumes/base/hands/{h}.png")
            
        if os.path.exists(target_path):
            try: images[h] = pygame.image.load(target_path).convert_alpha()
            except Exception: images[h] = pygame.Surface((10, 10), pygame.SRCALPHA)
        else:
            images[h] = pygame.Surface((10, 10), pygame.SRCALPHA)

def get_avatar_frame_adjustment(frame_name, cow_factor):
    current_anchor = avatar_frame_anchors.get(frame_name)
    reference_anchor = avatar_frame_anchors.get('type_l_open')
    if current_anchor is None or reference_anchor is None:
        return 0.0, 0.0

    frame_x, frame_y, frame_width, frame_height = current_anchor
    reference_x, reference_y, reference_width, reference_height = reference_anchor
    frame_width_scaled = int(frame_width * cow_factor * 0.40)
    frame_height_scaled = int(frame_height * cow_factor * 0.40)
    reference_width_scaled = int(reference_width * cow_factor * 0.40)
    reference_height_scaled = int(reference_height * cow_factor * 0.40)
    return (
        frame_x * frame_width_scaled / frame_width - reference_x * reference_width_scaled / reference_width,
        frame_y * frame_height_scaled / frame_height - reference_y * reference_height_scaled / reference_height,
    )

def reload_active_assets():
    global live_hat_surface, live_acc_surface, live_peri_surface
    render_cache.clear()

    def load_active_asset(paths, index, asset_type):
        if not paths:
            return None
        path = paths[index]
        try:
            return pygame.image.load(path).convert_alpha()
        except (OSError, pygame.error) as exc:
            print(f"Could not load {asset_type} asset '{path}': {exc}")
            return None

    live_hat_surface = load_active_asset(discovered_hat_paths, current_hat_index, "hat")
    live_acc_surface = load_active_asset(discovered_acc_paths, current_acc_index, "accessory")
    live_peri_surface = load_active_asset(discovered_peri_paths, current_peri_index, "peripheral")

# ==============================================================================
# CODE BLOCK 9 OF 18: REFRESH EXTERNAL ASSETS & SELECT COSTUME PRESETS
# ==============================================================================
def refresh_external_assets():
    previous_names = (
        get_active_hat_filename().casefold(),
        get_active_acc_filename().casefold(),
        get_active_peri_filename().casefold(),
    )
    scan_external_assets()
    if active_preset_kind == 'OUTFIT' and apply_saved_outfit(active_preset_name, persist_selection=False):
        return
    current_names = (
        get_active_hat_filename().casefold(),
        get_active_acc_filename().casefold(),
        get_active_peri_filename().casefold(),
    )
    apply_active_hat_profile()
    apply_active_acc_profile()
    apply_active_peri_profile()
    reload_active_assets()
    if current_names != previous_names:
        save_current_layout()

def get_costume_presets():
    costume_names = list(discovered_cos_paths)
    for virtual_style in ['PIRATE', 'DAPPER', 'PINKY', 'PONKY']:
        if virtual_style not in costume_names:
            costume_names.append(virtual_style)
    presets = [('COSTUME', name) for name in costume_names]
    presets.extend(('OUTFIT', name) for name in sorted(saved_outfits, key=str.casefold))
    return presets

def get_next_costume_mode():
    presets = get_costume_presets()
    current_preset = (active_preset_kind, active_preset_name)
    current_index = next(
        (index for index, preset in enumerate(presets)
         if preset[0] == current_preset[0] and preset[1].casefold() == current_preset[1].casefold()),
        -1,
    )
    return presets[(current_index + 1) % len(presets)]

def set_avatar_skin_mode(skin_mode, persist_selection):
    global current_hat_index, current_acc_index, selected_avatar_skin_mode
    global active_preset_kind, active_preset_name, selected_preset_kind, selected_preset_name
    active_preset_kind, active_preset_name = 'COSTUME', skin_mode
    layout['avatar_skin_mode'] = skin_mode
    layout['toggle_hat'] = False
    layout['toggle_acc'] = False

    if skin_mode == 'DAPPER':
        layout['toggle_hat'] = True
        layout['toggle_acc'] = True
        for idx, path in enumerate(discovered_hat_paths):
            if "TOP HAT" in os.path.basename(path).upper():
                current_hat_index = idx
                break
        for idx, path in enumerate(discovered_acc_paths):
            if "MOONOCLE" in os.path.basename(path).upper():
                current_acc_index = idx
                break
    elif skin_mode == 'PIRATE':
        layout['toggle_hat'] = True
        layout['toggle_acc'] = True
        for idx, path in enumerate(discovered_hat_paths):
            if "PIRATE" in os.path.basename(path).upper():
                current_hat_index = idx
                break
        for idx, path in enumerate(discovered_acc_paths):
            if "PATCH" in os.path.basename(path).upper():
                current_acc_index = idx
                break
    elif skin_mode in ('PINKY', 'PONKY'):
        layout['toggle_hat'] = True
        for idx, path in enumerate(discovered_hat_paths):
            hat_name = os.path.splitext(os.path.basename(path))[0]
            if hat_name.casefold() == skin_mode.casefold():
                current_hat_index = idx
                break

    apply_active_hat_profile()
    apply_active_acc_profile()
    load_avatar_skin_assets()
    reload_active_assets()
    if persist_selection and not state['is_bouncing']:
        selected_avatar_skin_mode = skin_mode
        selected_preset_kind, selected_preset_name = active_preset_kind, active_preset_name

# ==============================================================================
# CODE BLOCK 10 OF 18: FIND, APPLY & SAVE OUTFITS; TRACK ACTIVE PRESETS
# ==============================================================================
def find_asset_index(paths, asset_name):
    if not isinstance(asset_name, str):
        return None
    return next(
        (
            index for index, path in enumerate(paths)
            if os.path.splitext(os.path.basename(path))[0].casefold() == asset_name.casefold()
        ),
        None,
    )

def apply_saved_outfit(outfit_name, persist_selection):
    global current_hat_index, current_acc_index, current_peri_index
    global active_preset_kind, active_preset_name, selected_preset_kind, selected_preset_name
    if not isinstance(outfit_name, str):
        return False
    outfit = next(
        (value for name, value in saved_outfits.items() if name.casefold() == outfit_name.casefold()),
        None,
    )
    if outfit is None:
        control_state['outfit_message'] = f"Saved outfit '{outfit_name}' was not found."
        control_state['outfit_message_until'] = time.time() + 4
        return False

    missing_assets = []
    for kind, paths, index_name, toggle_key, prefix in (
        ('hat', discovered_hat_paths, 'current_hat_index', 'toggle_hat', 'hat'),
        ('accessory', discovered_acc_paths, 'current_acc_index', 'toggle_acc', 'acc'),
        ('peripheral', discovered_peri_paths, 'current_peri_index', 'toggle_peri', 'peri'),
    ):
        item = outfit.get(kind, {})
        if not isinstance(item, dict):
            item = {}
        asset_name = item.get('name')
        for axis, minimum, maximum in (
            ('x', -800, 800),
            ('y', -800, 800),
            ('scale', -100, 500),
            ('rotation', -180, 180),
        ):
            try:
                value = int(item.get(axis, 0))
            except (TypeError, ValueError):
                value = 0
            if axis in ('x', 'y') and not minimum <= value <= maximum:
                value = 0
            else:
                value = max(minimum, min(value, maximum))
            layout[f'{prefix}_offset_{axis}' if axis in ('x', 'y') else f'{prefix}_{axis}'] = value
        layout[f'mirror_{prefix}'] = bool(item.get('mirror_x', False))
        layout[f'{prefix}_layer'] = normalize_asset_layer(item.get('layer', 'normal'))

        asset_index = find_asset_index(paths, asset_name)
        if asset_index is None:
            layout[toggle_key] = False
            if item.get('enabled', False):
                missing_assets.append(str(asset_name or f'unknown {kind}'))
            continue

        if index_name == 'current_hat_index':
            current_hat_index = asset_index
        elif index_name == 'current_acc_index':
            current_acc_index = asset_index
        else:
            current_peri_index = asset_index
        layout[toggle_key] = bool(item.get('enabled', False))

    active_preset_kind, active_preset_name = 'OUTFIT', outfit_name
    if persist_selection and not state['is_bouncing']:
        selected_preset_kind, selected_preset_name = active_preset_kind, active_preset_name
    if missing_assets:
        control_state['outfit_message'] = "Missing assets: " + ", ".join(missing_assets)
        control_state['outfit_message_until'] = time.time() + 4
    load_avatar_skin_assets()
    reload_active_assets()
    if persist_selection and not state['is_bouncing']:
        save_current_layout()
    return True

def save_named_outfit(outfit_name):
    global active_preset_kind, active_preset_name, selected_preset_kind, selected_preset_name
    name = outfit_name.strip()
    reserved_names = set(discovered_cos_paths) | {'BASE', 'PIRATE', 'DAPPER', 'PINKY', 'PONKY'}
    invalid_reason = None
    if not name:
        invalid_reason = "Enter a name for the outfit."
    elif len(name) > 32:
        invalid_reason = "Outfit names must be 32 characters or fewer."
    elif not name.isprintable():
        invalid_reason = "Outfit names cannot contain control characters."
    elif name.casefold() in {reserved.casefold() for reserved in reserved_names}:
        invalid_reason = "That name is reserved for a built-in set."

    if invalid_reason:
        control_state['outfit_message'] = invalid_reason
        control_state['outfit_message_until'] = time.time() + 4
        return False

    existing_name = next((saved for saved in saved_outfits if saved.casefold() == name.casefold()), None)
    if existing_name is not None:
        name = existing_name
    saved_outfits[name] = {
        'hat': {
            'name': get_active_hat_filename() if discovered_hat_paths else '',
            'enabled': bool(layout['toggle_hat']),
            'layer': normalize_asset_layer(layout['hat_layer']),
            'mirror_x': bool(layout['mirror_hat']),
            'x': layout['hat_offset_x'],
            'y': layout['hat_offset_y'],
            'scale': layout['hat_scale'],
            'rotation': layout['hat_rotation'],
        },
        'accessory': {
            'name': get_active_acc_filename() if discovered_acc_paths else '',
            'enabled': bool(layout['toggle_acc']),
            'layer': normalize_asset_layer(layout['acc_layer']),
            'mirror_x': bool(layout['mirror_acc']),
            'x': layout['acc_offset_x'],
            'y': layout['acc_offset_y'],
            'scale': layout['acc_scale'],
            'rotation': layout['acc_rotation'],
        },
        'peripheral': {
            'name': get_active_peri_filename() if discovered_peri_paths else '',
            'enabled': bool(layout['toggle_peri']),
            'layer': normalize_asset_layer(layout['peri_layer']),
            'mirror_x': bool(layout['mirror_peri']),
            'x': layout['peri_offset_x'],
            'y': layout['peri_offset_y'],
            'scale': layout['peri_scale'],
            'rotation': layout['peri_rotation'],
        },
    }
    active_preset_kind, active_preset_name = 'OUTFIT', name
    selected_preset_kind, selected_preset_name = active_preset_kind, active_preset_name
    control_state['outfit_message'] = f"Saved outfit: {name}"
    control_state['outfit_message_until'] = time.time() + 4
    save_current_layout()
    return True

def set_active_preset(preset, persist_selection):
    preset_kind, preset_name = preset
    if preset_kind == 'COSTUME':
        set_avatar_skin_mode(preset_name, persist_selection)
        if persist_selection and not state['is_bouncing']:
            save_current_layout()
        return True
    if preset_kind == 'OUTFIT':
        return apply_saved_outfit(preset_name, persist_selection)
    return False

def get_active_preset_label():
    return active_preset_name

# ==============================================================================
# CODE BLOCK 11 OF 18: AFK/WALL-TAP HELPERS & INITIAL PRESET RESTORE
# ==============================================================================
def begin_afk_bounce():
    global afk_outfit_snapshot
    if state['is_bouncing']:
        return
    afk_outfit_snapshot = {
        'current_hat_index': current_hat_index,
        'current_acc_index': current_acc_index,
        'current_peri_index': current_peri_index,
        'layout': {
            key: layout[key]
            for key in (
                'avatar_skin_mode', 'toggle_hat', 'toggle_acc', 'toggle_peri',
                'hat_offset_x', 'hat_offset_y', 'hat_scale', 'hat_rotation',
                'mirror_hat', 'hat_layer', 'acc_offset_x', 'acc_offset_y', 'acc_scale',
                'acc_rotation', 'mirror_acc', 'acc_layer',
                'peri_offset_x', 'peri_offset_y', 'peri_scale', 'peri_rotation',
                'mirror_peri', 'peri_layer'
            )
        }
    }
    state['is_bouncing'] = True

def end_afk_bounce():
    global afk_outfit_snapshot, current_hat_index, current_acc_index, current_peri_index
    global active_preset_kind, active_preset_name
    state['is_bouncing'] = False
    if afk_outfit_snapshot is None:
        return
    current_hat_index = afk_outfit_snapshot['current_hat_index']
    current_acc_index = afk_outfit_snapshot['current_acc_index']
    current_peri_index = afk_outfit_snapshot['current_peri_index']
    layout.update(afk_outfit_snapshot['layout'])
    layout['avatar_skin_mode'] = selected_avatar_skin_mode
    active_preset_kind, active_preset_name = selected_preset_kind, selected_preset_name
    afk_outfit_snapshot = None
    load_avatar_skin_assets()
    reload_active_assets()

def start_wall_tap(now_time):
    if state['wall_tap_return_arm_state'] is not None:
        return
    state['wall_tap_return_arm_state'] = state['current_arm_state']
    state['current_arm_state'] = 'right' if state['current_arm_state'] == 'left' else 'left'
    state['wall_tap_until'] = now_time + 0.18
    active_peripheral = get_active_peri_filename().casefold()
    if kbm_pose_frames_active and active_peripheral == 'kbm':
        pose = state['kbm_wall_tap_next_pose']
        state['wall_tap_kbm_pose'] = pose if pose in images else 'lift_open'
        state['kbm_wall_tap_next_pose'] = (
            'lift_open' if pose == 'left_raised' else 'left_raised'
        )
    else:
        state['wall_tap_kbm_pose'] = None

def finish_wall_tap():
    if state['wall_tap_return_arm_state'] is not None:
        state['current_arm_state'] = state['wall_tap_return_arm_state']
        state['wall_tap_return_arm_state'] = None
        state['wall_tap_until'] = 0.0
        state['wall_tap_kbm_pose'] = None

load_saved_layout()
selected_avatar_skin_mode = layout['avatar_skin_mode']
if active_preset_kind == 'OUTFIT' and any(
    name.casefold() == active_preset_name.casefold() for name in saved_outfits
):
    selected_preset_kind, selected_preset_name = 'OUTFIT', active_preset_name
    apply_saved_outfit(active_preset_name, persist_selection=False)
else:
    active_preset_kind, active_preset_name = 'COSTUME', layout['avatar_skin_mode']
    selected_preset_kind, selected_preset_name = active_preset_kind, active_preset_name
    load_avatar_skin_assets()
    reload_active_assets()
# ==============================================================================
# CODE BLOCK 12 OF 18: UI DRAWING HELPERS, DROPDOWNS & MODULE CONTROL BAR
# ==============================================================================
def draw_vector_folder(win_surface, x, y):
    pygame.draw.rect(win_surface, (255, 255, 255), (x, y + 3, 14, 10), border_radius=1)
    pygame.draw.polygon(win_surface, (255, 255, 255), [(x, y + 3), (x + 4, y + 3), (x + 6, y + 5), (x, y + 5)])
def draw_vector_refresh(win_surface, cx, cy):
    pygame.draw.circle(win_surface, (255, 255, 255), (cx, cy), 6, width=2)
    pygame.draw.rect(win_surface, (50, 50, 50), (cx + 2, cy - 6, 5, 5))
    pygame.draw.polygon(win_surface, (255, 255, 255), [(cx + 2, cy - 4), (cx + 6, cy - 1), (cx + 6, cy - 6)])

def get_dropdown_items(kind):
    if kind == 'set':
        return [
            (f"{name} (SAVED)" if preset_kind == 'OUTFIT' else name, (preset_kind, name))
            for preset_kind, name in get_costume_presets()
        ]
    if kind in ('acc_layer', 'hat_layer', 'peri_layer'):
        return [(label, value) for label, value in (
            ('Behind', 'behind'),
            ('Normal', 'normal'),
            ('Front', 'front'),
        )]
    paths = {
        'acc': discovered_acc_paths,
        'hat': discovered_hat_paths,
        'peri': discovered_peri_paths,
    }[kind]
    return [('OFF', None)] + [
        (os.path.splitext(os.path.basename(path))[0], index)
        for index, path in enumerate(paths)
    ]

def get_dropdown_rect(kind):
    x, y = {
        'acc': (10, 42),
        'hat': (270, 42),
        'peri': (530, 42),
        'set': (530, 72),
        'acc_layer': (10, 68),
        'hat_layer': (270, 68),
        'peri_layer': (530, 68),
    }[kind]
    items = get_dropdown_items(kind)
    visible_count = min(8, len(items))
    return pygame.Rect(x, y, 250, max(1, visible_count) * 24 + 2)

def draw_dropdown_menu(win_surface):
    kind = control_state['dropdown']
    if kind is None:
        return
    items = get_dropdown_items(kind)
    if not items:
        return
    menu_rect = get_dropdown_rect(kind)
    visible_count = (menu_rect.height - 2) // 24
    max_scroll = max(0, len(items) - visible_count)
    control_state['dropdown_scroll'] = max(
        0, min(control_state['dropdown_scroll'], max_scroll)
    )
    scroll = control_state['dropdown_scroll']

    pygame.draw.rect(win_surface, (20, 20, 20), menu_rect, border_radius=4)
    pygame.draw.rect(win_surface, (120, 120, 120), menu_rect, width=1, border_radius=4)
    for row in range(visible_count):
        item_index = scroll + row
        label, value = items[item_index]
        row_rect = pygame.Rect(menu_rect.x + 1, menu_rect.y + 1 + row * 24, menu_rect.width - 2, 24)
        if kind == 'set':
            selected = value == (active_preset_kind, active_preset_name)
        elif kind in ('acc_layer', 'hat_layer', 'peri_layer'):
            layer_key = kind.replace('_layer', '_layer')
            selected = value == layout[layer_key]
        else:
            current_index, toggle_key = {
                'acc': (current_acc_index, 'toggle_acc'),
                'hat': (current_hat_index, 'toggle_hat'),
                'peri': (current_peri_index, 'toggle_peri'),
            }[kind]
            selected = (
                value is None and not layout[toggle_key]
                or value is not None and value == current_index and layout[toggle_key]
            )
        if selected:
            pygame.draw.rect(win_surface, (0, 100, 130), row_rect)

        fitted_label = label
        while fitted_label and ui_font.size(fitted_label)[0] > row_rect.width - 12:
            fitted_label = fitted_label[:-1]
        if fitted_label != label:
            fitted_label = fitted_label.rstrip() + "..."
        win_surface.blit(get_ui_text(fitted_label), (row_rect.x + 6, row_rect.y + 4))

def draw_ui_controls(win_surface):
    slider_container_top = 102
    gl_color = (0, 160, 100) if layout['toggle_acc'] else (70, 70, 70)
    cr_color = (220, 130, 0) if layout['toggle_hat'] else (70, 70, 70)
    pe_color = (0, 160, 220) if layout['toggle_peri'] else (70, 70, 70)
    af_color = (220, 60, 120) if layout['toggle_force_afk'] else (70, 70, 70)
    
    modules_config = [
        (10, 175, gl_color, get_active_acc_filename, 'toggle_acc', 'ACC: ', True),
        (270, 175, cr_color, get_active_hat_filename, 'toggle_hat', 'HAT: ', True),
        (530, 205, pe_color, get_active_peri_filename, 'toggle_peri', 'PERI: ', True),
        (830, 175, af_color, lambda: "ACTIVE AFK" if layout['toggle_force_afk'] else "UNLOCKED", 'toggle_force_afk', 'AFK: ', False)
    ]
    for x_start, module_width, col, label_fn, toggle_k, prefix, has_utils in modules_config:
        pygame.draw.rect(win_surface, col, (x_start, 10, module_width, 30), border_radius=6)
        pygame.draw.polygon(win_surface, (255, 255, 255), [(x_start + 8, 25), (x_start + 14, 19), (x_start + 14, 31)]) 
        pygame.draw.polygon(win_surface, (255, 255, 255), [(x_start + module_width - 8, 25), (x_start + module_width - 14, 19), (x_start + module_width - 14, 31)])
        if has_utils:
            pygame.draw.rect(win_surface, (50, 50, 50), (x_start + module_width + 7, 10, 32, 30), border_radius=4)
            pygame.draw.rect(win_surface, (50, 50, 50), (x_start + module_width + 43, 10, 32, 30), border_radius=4)
            draw_vector_folder(win_surface, x_start + module_width + 15, 11)
            draw_vector_refresh(win_surface, x_start + module_width + 59, 25)
        lbl_str = f"{prefix}{label_fn()[:8].upper()}" if (layout[toggle_k] or toggle_k=='toggle_force_afk') else f"{prefix}OFF"
        t_surf = get_ui_text(lbl_str, bold=True)
        label_width = module_width - 45 if has_utils else module_width
        win_surface.blit(t_surf, (x_start + 10 + (label_width - t_surf.get_width()) // 2, 17))
        if has_utils:
            pygame.draw.polygon(
                win_surface, (255, 255, 255),
                [(x_start + label_width + 13, 22), (x_start + label_width + 19, 22), (x_start + label_width + 16, 26)],
            )

    for x_start, kind, layer_key in (
        (10, 'acc_layer', 'acc_layer'),
        (270, 'hat_layer', 'hat_layer'),
        (530, 'peri_layer', 'peri_layer'),
    ):
        layer_rect = pygame.Rect(x_start, 42, 175, 24)
        pygame.draw.rect(win_surface, (45, 45, 45), layer_rect, border_radius=4)
        pygame.draw.rect(win_surface, (80, 80, 80), layer_rect, width=1, border_radius=4)
        label = get_ui_text(f"LAYER: {layout[layer_key].upper()}", bold=True)
        win_surface.blit(label, (x_start + 8, 47))
        pygame.draw.polygon(
        win_surface,
        (255, 255, 255),
        [(x_start + 161, 51), (x_start + 167, 51), (x_start + 164, 55)],
        )
    # ==========================================================================
    # CODE BLOCK 13 OF 18: UI DRAWING - HUD, PRESETS, OUTFITS & SLIDERS
    # ==========================================================================
    hud_color = (0, 150, 150) if layout['hud_visible'] else (100, 100, 100)
    pygame.draw.rect(win_surface, hud_color, (10, 72, 395, 25), border_radius=4)
    win_surface.blit(get_ui_text("PARAMETERS HUD DASHBOARD", bold=True), (25, 76))
    pygame.draw.polygon(win_surface, (255, 255, 255), [(380, 81), (385, 87), (375, 87)] if layout['hud_visible'] else [(375, 85), (385, 85), (380, 91)])
    
    pygame.draw.rect(win_surface, (45, 45, 45), (415, 72, 105, 25), border_radius=4)
    pygame.draw.rect(win_surface, BACKGROUND_PRESETS[layout['active_bg_index']], (422, 76, 16, 16), border_radius=2)
    win_surface.blit(get_ui_text("CHROMA", bold=True), (446, 76))

    skin_box_color = (180, 40, 90) if layout['avatar_skin_mode'] != 'BASE' else (55, 55, 55)
    pygame.draw.rect(win_surface, skin_box_color, (530, 72, 120, 25), border_radius=4)
    skin_lbl = f"SET: {get_active_preset_label()[:10]}"
    win_surface.blit(get_ui_text(skin_lbl, bold=True), (540, 76))
    pygame.draw.polygon(win_surface, (255, 255, 255), [(636, 81), (642, 81), (639, 85)])
    save_button_color = (30, 110, 150) if control_state['outfit_name_prompt'] else (45, 45, 45)
    pygame.draw.rect(win_surface, save_button_color, (660, 72, 120, 25), border_radius=4)
    save_label = (
        f"NAME: {control_state['outfit_name_buffer'][:12]}_"
        if control_state['outfit_name_prompt']
        else "SAVE SET"
    )
    win_surface.blit(get_ui_text(save_label, bold=True), (670, 76))
    if time.time() < control_state['outfit_message_until']:
        message = get_ui_text(control_state['outfit_message'])
        win_surface.blit(message, (790, 50))

    if layout['hud_visible']:
        box_h = (len(SLIDER_KEYS) * 33) + 20
        pygame.draw.rect(win_surface, (30, 30, 30), (10, slider_container_top, 610, box_h), border_radius=12)
        for idx, k in enumerate(SLIDER_KEYS):
            y_pos = (slider_container_top + 15) + (idx * 33)
            lbl = "Afk Idle Delay" if k == 'kbm_afk_delay' else k.replace('_offset_', ' ').replace('_', ' ').replace('top hat', 'hat').title()
            if k.endswith('_offset_y'):
                lbl += ' (+up)'
            if k.endswith('_scale'):
                lbl = lbl.replace('Scale', 'Size (%)')
            win_surface.blit(get_ui_text(lbl), (25, y_pos - 1))
            pygame.draw.rect(win_surface, (60, 60, 60), (150, y_pos + 6, 250, 4), border_radius=2)
            min_v, max_v = get_slider_bounds(k)
            pct = (layout[k] - min_v) / (max_v - min_v)
            pygame.draw.circle(win_surface, (0, 180, 255), (int(150 + (pct * 250)), y_pos + 8), 6)
            pygame.draw.rect(win_surface, (70, 70, 70) if control_state['active_text_field'] == k else (45, 45, 45), (435, y_pos - 2, 60, 20), border_radius=4)
            pygame.draw.rect(win_surface, (0, 180, 255) if control_state['active_text_field'] == k else (80, 80, 80), (435, y_pos - 2, 60, 20), width=1, border_radius=4)
            if control_state['active_text_field'] == k:
                value_text = control_state['text_buffer']
            elif k.endswith('_scale'):
                value_text = f"{layout[k]:+d}%"
            else:
                value_text = str(layout[k])
            cached_value = slider_value_cache.get(k)
            if cached_value is None or cached_value[0] != value_text:
                cached_value = (value_text, ui_font.render(value_text, True, (255, 255, 255)))
                slider_value_cache[k] = cached_value
            win_surface.blit(cached_value[1], (443, y_pos + 1))
            for button_x, label in ((412, "-"), (498, "+")):
                pygame.draw.rect(win_surface, (50, 50, 50), (button_x, y_pos - 2, 20, 20), border_radius=4)
                pygame.draw.rect(win_surface, (90, 90, 90), (button_x, y_pos - 2, 20, 20), width=1, border_radius=4)
                button_text = get_ui_text(label, bold=True)
                win_surface.blit(button_text, (button_x + (20 - button_text.get_width()) // 2, y_pos))
            mirror_key = MIRROR_SLIDER_KEYS.get(k)
            if mirror_key:
                mirror_rect = pygame.Rect(530, y_pos - 2, 80, 20)
                is_mirrored = layout[mirror_key]
                pygame.draw.rect(
                    win_surface,
                    (0, 100, 130) if is_mirrored else (45, 45, 45),
                    mirror_rect,
                    border_radius=4,
                )
                pygame.draw.rect(
                    win_surface,
                    (0, 180, 255) if is_mirrored else (80, 80, 80),
                    mirror_rect,
                    width=1,
                    border_radius=4,
                )
                mirror_label = get_ui_text("FLIP X", bold=True)
                win_surface.blit(
                    mirror_label,
                    (
                        mirror_rect.centerx - mirror_label.get_width() // 2,
                        y_pos,
                    ),
                )
    draw_dropdown_menu(win_surface)
# ==============================================================================
# CODE BLOCK 14 OF 18: UI CLICK HANDLER - DROPDOWNS, HUD, PRESETS & ACCESSORIES
# ==============================================================================
def handle_ui_mouse_clicks(scale_x, scale_y, sliders_box_height):
    global dragging_target, current_hat_index, current_acc_index, current_peri_index
    if control_state['dropdown'] is not None:
        kind = control_state['dropdown']
        menu_rect = get_dropdown_rect(kind)
        if menu_rect.collidepoint(scale_x, scale_y):
            items = get_dropdown_items(kind)
            visible_count = (menu_rect.height - 2) // 24
            row = int((scale_y - menu_rect.y - 1) // 24)
            item_index = control_state['dropdown_scroll'] + row
            if 0 <= row < visible_count and item_index < len(items):
                _, value = items[item_index]
                control_state['dropdown'] = None
                control_state['dropdown_scroll'] = 0
                if kind in ('acc_layer', 'hat_layer', 'peri_layer'):
                    layout[kind] = normalize_asset_layer(value)
                    save_current_layout()
                elif kind == 'set':
                    set_active_preset(value, persist_selection=not state['is_bouncing'])
                elif value is None:
                    layout[{'acc': 'toggle_acc', 'hat': 'toggle_hat', 'peri': 'toggle_peri'}[kind]] = False
                    save_current_layout()
                else:
                    if kind == 'acc':
                        current_acc_index = value
                        layout['toggle_acc'] = True
                        apply_active_acc_profile()
                    elif kind == 'hat':
                        current_hat_index = value
                        layout['toggle_hat'] = True
                        apply_active_hat_profile()
                    else:
                        current_peri_index = value
                        layout['toggle_peri'] = True
                        apply_active_peri_profile()
                    reload_active_assets()
                    save_current_layout()
            else:
                control_state['dropdown'] = None
                control_state['dropdown_scroll'] = 0
            return True
        control_state['dropdown'] = None
        control_state['dropdown_scroll'] = 0

    if 42 <= scale_y <= 66:
        if 10 <= scale_x <= 185:
            control_state['dropdown'] = 'acc_layer'
            control_state['dropdown_scroll'] = 0
            return True
        if 270 <= scale_x <= 445:
            control_state['dropdown'] = 'hat_layer'
            control_state['dropdown_scroll'] = 0
            return True
        if 530 <= scale_x <= 705:
            control_state['dropdown'] = 'peri_layer'
            control_state['dropdown_scroll'] = 0
            return True

    if 10 <= scale_x <= 405 and 72 <= scale_y <= 97: layout['hud_visible'] = not layout['hud_visible']; save_current_layout(); return True
    if 415 <= scale_x <= 520 and 72 <= scale_y <= 97: layout['active_bg_index'] = (layout['active_bg_index'] + 1) % len(BACKGROUND_PRESETS); save_current_layout(); return True
    
    if 530 <= scale_x <= 650 and 72 <= scale_y <= 97:
        control_state['dropdown'] = 'set'
        control_state['dropdown_scroll'] = 0
        return True
    if 660 <= scale_x <= 780 and 72 <= scale_y <= 97:
        control_state['outfit_name_prompt'] = True
        control_state['active_text_field'] = None
        control_state['outfit_name_buffer'] = ""
        control_state['outfit_message'] = "Type a set name, then press Enter. Esc cancels."
        control_state['outfit_message_until'] = time.time() + 30
        return True

    if 10 <= scale_y <= 40:
        if 192 <= scale_x <= 224:
            try: os.startfile(os.path.abspath(os.path.join("assets", "accessories")))
            except Exception: pass
            refresh_external_assets(); return True
        if 228 <= scale_x <= 260: refresh_external_assets(); return True
        if 10 <= scale_x <= 35 and layout['toggle_acc'] and discovered_acc_paths: current_acc_index = (current_acc_index - 1) % len(discovered_acc_paths); apply_active_acc_profile(); reload_active_assets(); save_current_layout(); return True
        if 150 <= scale_x <= 185 and layout['toggle_acc'] and discovered_acc_paths: current_acc_index = (current_acc_index + 1) % len(discovered_acc_paths); apply_active_acc_profile(); reload_active_assets(); save_current_layout(); return True
        if 35 <= scale_x <= 150:
            control_state['dropdown'] = 'acc'
            control_state['dropdown_scroll'] = 0
            return True
        if 10 <= scale_x <= 185: layout['toggle_acc'] = not layout['toggle_acc']; save_current_layout(); return True
        if 452 <= scale_x <= 484:
            try: os.startfile(os.path.abspath(os.path.join("assets", "hats")))
            except Exception: pass
            refresh_external_assets(); return True
    # ==========================================================================
    # CODE BLOCK 15 OF 18: UI CLICK HANDLER - HATS, PERIPHERALS, AFK & SLIDERS
    # ==========================================================================
        if 488 <= scale_x <= 520: refresh_external_assets(); return True
        if 270 <= scale_x <= 295 and layout['toggle_hat'] and discovered_hat_paths: current_hat_index = (current_hat_index - 1) % len(discovered_hat_paths); apply_active_hat_profile(); reload_active_assets(); save_current_layout(); return True
        if 410 <= scale_x <= 445 and layout['toggle_hat'] and discovered_hat_paths: current_hat_index = (current_hat_index + 1) % len(discovered_hat_paths); apply_active_hat_profile(); reload_active_assets(); save_current_layout(); return True
        if 295 <= scale_x <= 410:
            control_state['dropdown'] = 'hat'
            control_state['dropdown_scroll'] = 0
            return True
        if 270 <= scale_x <= 445: layout['toggle_hat'] = not layout['toggle_hat']; save_current_layout(); return True
        if 742 <= scale_x <= 774:
            try: os.startfile(os.path.abspath(os.path.join("assets", "peripherals")))
            except Exception: pass
            refresh_external_assets(); return True
        if 778 <= scale_x <= 810: refresh_external_assets(); return True
        if 530 <= scale_x <= 555 and layout['toggle_peri'] and discovered_peri_paths: current_peri_index = (current_peri_index - 1) % len(discovered_peri_paths); apply_active_peri_profile(); reload_active_assets(); save_current_layout(); return True
        if 700 <= scale_x <= 735 and layout['toggle_peri'] and discovered_peri_paths: current_peri_index = (current_peri_index + 1) % len(discovered_peri_paths); apply_active_peri_profile(); reload_active_assets(); save_current_layout(); return True
        if 555 <= scale_x <= 700:
            control_state['dropdown'] = 'peri'
            control_state['dropdown_scroll'] = 0
            return True
        if 530 <= scale_x <= 735: layout['toggle_peri'] = not layout['toggle_peri']; save_current_layout(); return True
        if 830 <= scale_x <= 1005:
            layout['toggle_force_afk'] = not layout['toggle_force_afk']
            if not layout['toggle_force_afk']: end_afk_bounce()
            save_current_layout(); return True
    if layout['hud_visible'] and 10 <= scale_x <= 620 and 102 <= scale_y <= 102 + sliders_box_height:
        for idx, k in enumerate(SLIDER_KEYS):
            r_y = 117 + (idx * 33)
            mirror_key = MIRROR_SLIDER_KEYS.get(k)
            if mirror_key and 530 <= scale_x <= 610 and r_y - 2 <= scale_y <= r_y + 18:
                layout[mirror_key] = not layout[mirror_key]
                if mirror_key in ('mirror_hat', 'mirror_acc', 'mirror_peri'):
                    prefix = mirror_key.removeprefix('mirror_')
                    profiles = {
                        'hat': hat_profiles,
                        'acc': acc_profiles,
                        'peri': peri_profiles,
                    }[prefix]
                    asset_name = {
                        'hat': get_active_hat_filename(),
                        'acc': get_active_acc_filename(),
                        'peri': get_active_peri_filename(),
                    }[prefix].upper()
                    profiles[asset_name] = get_asset_profile(prefix)
                save_current_layout()
                return True
            if 412 <= scale_x <= 432 and r_y - 2 <= scale_y <= r_y + 18:
                min_v, max_v = get_slider_bounds(k)
                layout[k] = max(min_v, min(layout[k] - 1, max_v))
                save_current_layout()
                return True
            if 498 <= scale_x <= 518 and r_y - 2 <= scale_y <= r_y + 18:
                min_v, max_v = get_slider_bounds(k)
                layout[k] = max(min_v, min(layout[k] + 1, max_v))
                save_current_layout()
                return True
            if 435 <= scale_x <= 495 and r_y - 2 <= scale_y <= r_y + 18:
                control_state['active_text_field'] = k
                control_state['text_buffer'] = str(layout[k])
                control_state['just_activated_field'] = True
                return True
            elif 140 <= scale_x <= 400 and r_y <= scale_y <= r_y + 20: dragging_target = k; return True
    return False

gp_state_block = XINPUT_STATE()
# ==============================================================================
# CODE BLOCK 16 OF 18: MAIN LOOP - INPUT ACTIVITY, AFK STATE & BLINKING
# ==============================================================================
def main():
    global dragging_target, screen
    load_avatar_skin_assets(); reload_active_assets()
    running = True
    canvas = pygame.Surface((DEFAULT_WIDTH, DEFAULT_HEIGHT))
    while running:
        now_time = time.time()
        idle_ready = (
            now_time - state['last_keyboard_activity_time'] >= 2.5
            and not state['is_bouncing']
            and control_state['active_text_field'] is None
            and control_state['dropdown'] is None
            and not control_state['outfit_name_prompt']
        )
        clock.tick(30 if idle_ready else 60)
        kbm_animation_active = (
            kbm_pose_frames_active
            and get_active_peri_filename().casefold() == 'kbm'
        )
        guitar_animation_active = (
            kbm_pose_frames_active
            and 'left_raised' in images
            and get_active_peri_filename().casefold() == 'guitar'
        )
        s_box_h = (len(SLIDER_KEYS) * 33) + 20
        action_triggered = False
        non_mouse_action_triggered = False
        mouse_click_triggered = False
        controller_input_triggered = False
        m_down = bool((user32.GetAsyncKeyState(1) & 0x8000) or (user32.GetAsyncKeyState(2) & 0x8000))
        if m_down and not state['prev_mouse_down']:
            mx, my = pygame.mouse.get_pos()
            sx, sy = mx * (DEFAULT_WIDTH / control_state['current_width']), my * (DEFAULT_HEIGHT / control_state['current_height'])
            is_ui = False
            if 10 <= sy <= 40 and 10 <= sx <= 1005: is_ui = True
            elif 42 <= sy <= 66 and 10 <= sx <= 705: is_ui = True
            elif 72 <= sy <= 97 and 10 <= sx <= 780: is_ui = True
            elif layout['hud_visible'] and 10 <= sx <= 620 and 102 <= sy <= 102 + s_box_h: is_ui = True
            if not (pygame.display.get_active() and is_ui):
                action_triggered = True
                mouse_click_triggered = True
        state['prev_mouse_down'] = m_down
        kb_stroke = False
        keyboard_keys_down = False
        for vk in [0x57, 0x41, 0x53, 0x44, 0x20, 0x10, 0x11, 0x12, 0x43, 0x51, 0x45, 0x52, 0x46, 0x5A, 0x58]:
            is_p = bool(user32.GetAsyncKeyState(vk) & 0x8000)
            if is_p: keyboard_keys_down = True
            if is_p and not state['last_scanned_keys'][vk]: kb_stroke = True
            state['last_scanned_keys'][vk] = is_p
        if kb_stroke:
            action_triggered = True
            non_mouse_action_triggered = True
        newly_pressed_buttons = 0
        right_stick_x_pulsed = False
        if xinput and xinput.XInputGetState(0, ctypes.byref(gp_state_block)) == 0:
            gp = gp_state_block.Gamepad
            lx, ly = abs(gp.sThumbLX) > 12000, abs(gp.sThumbLY) > 12000
            rx, ry = abs(gp.sThumbRX) > 12000, abs(gp.sThumbRY) > 12000
            right_stick_x_pulsed = rx and not state['prev_rx_state']
            stick_pulsed = (lx and not state['prev_lx_state']) or (ly and not state['prev_ly_state']) or (rx and not state['prev_rx_state']) or (ry and not state['prev_ry_state'])
            btn_pulsed = (gp.wButtons != state['prev_wButtons'] and gp.wButtons != 0)
            newly_pressed_buttons = gp.wButtons & ~state['prev_wButtons']
            lt_pulsed, rt_pulsed = (gp.bLeftTrigger > 30 and state['prev_bLeftTrigger'] <= 30), (gp.bRightTrigger > 30 and state['prev_bRightTrigger'] <= 30)
            if stick_pulsed or btn_pulsed or lt_pulsed or rt_pulsed:
                action_triggered = True
                non_mouse_action_triggered = True
                controller_input_triggered = True
            state['prev_wButtons'], state['prev_bLeftTrigger'], state['prev_bRightTrigger'] = gp.wButtons, gp.bLeftTrigger, gp.bRightTrigger
            state['prev_lx_state'], state['prev_ly_state'], state['prev_rx_state'], state['prev_ry_state'] = lx, ly, rx, ry
        if controller_input_triggered:
            switch_peripheral_for_input('controller')
        elif kb_stroke or mouse_click_triggered:
            switch_peripheral_for_input('kbm')
        state['kbm_keys_down'] = keyboard_keys_down
        if kbm_animation_active and kb_stroke:
            state['kbm_keyboard_side'] = 'r' if state['kbm_keyboard_side'] == 'l' else 'l'
            state['kbm_last_keypress_time'] = now_time
            state['kbm_mouse_tap_until'] = 0.0
        if kbm_animation_active and mouse_click_triggered:
            if state['kbm_mouse_pending_until'] <= now_time:
                state['kbm_mouse_pending_until'] = now_time + KBM_MOUSE_PENDING_SECONDS
        if guitar_animation_active:
            if (
                newly_pressed_buttons & GUITAR_RIGHT_TAP_BUTTONS
                or right_stick_x_pulsed
            ):
                state['guitar_tap_side'] = 'right'
                state['guitar_tap_start_strength'] = get_guitar_tap_strength(now_time)
                state['guitar_last_input_time'] = now_time
            elif newly_pressed_buttons & GUITAR_LEFT_TAP_BUTTONS:
                state['guitar_tap_side'] = 'left'
                state['guitar_tap_start_strength'] = get_guitar_tap_strength(now_time)
                state['guitar_last_input_time'] = now_time
        if kbm_animation_active and state['kbm_mouse_pending_until'] > now_time:
            key_quiet = (
                not keyboard_keys_down
                and (
                    state['kbm_last_keypress_time'] == 0.0
                    or now_time - state['kbm_last_keypress_time'] >= KBM_KEYBOARD_QUIET_SECONDS
                )
            )
            tap_ready = (
                key_quiet
                and now_time >= state['kbm_mouse_tap_until']
                and now_time >= state['kbm_mouse_cooldown_until']
            )
            if tap_ready:
                state['kbm_mouse_tap_until'] = now_time + KBM_MOUSE_TAP_SECONDS
                state['kbm_mouse_cooldown_until'] = now_time + KBM_MOUSE_COOLDOWN_SECONDS
                state['kbm_mouse_pending_until'] = 0.0
        elif state['kbm_mouse_pending_until'] and now_time >= state['kbm_mouse_pending_until']:
            state['kbm_mouse_pending_until'] = 0.0
        if action_triggered or control_state['active_text_field']:
            state['last_keyboard_activity_time'] = now_time
            if state['is_bouncing']: end_afk_bounce()
            finish_wall_tap()
            layout['toggle_force_afk'] = False
            if non_mouse_action_triggered and not kbm_animation_active:
                state['current_arm_state'] = 'right' if state['current_arm_state'] == 'left' else 'left'
        else:
            if (now_time - state['last_keyboard_activity_time'] >= float(layout['kbm_afk_delay'])) or layout['toggle_force_afk']:
                begin_afk_bounce()
        if state['wall_tap_return_arm_state'] is not None and now_time >= state['wall_tap_until']:
            finish_wall_tap()
        if state['eyes_open']:
            if random.randint(1, 1000) <= 4: state['eyes_open'] = False; state['blink_ends_at'] = now_time + random.uniform(0.120, 0.170)
        else:
            if now_time >= state['blink_ends_at']:
                state['eyes_open'] = True
                if random.randint(1, 100) <= 15 and not state['is_double_blinking']: state['eyes_open'] = False; state['is_double_blinking'] = True; state['blink_ends_at'] = now_time + random.uniform(0.070, 0.110)
                else: state['is_double_blinking'] = False
        # ==========================================================================
        # CODE BLOCK 17 OF 18: MAIN LOOP - WINDOW EVENTS & SLIDER INTERACTION
        # ==========================================================================
        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            elif event.type == pygame.VIDEORESIZE:
                control_state['current_width'], control_state['current_height'] = event.size
                screen = pygame.display.set_mode((event.w, event.h), pygame.HWSURFACE | pygame.DOUBLEBUF | pygame.RESIZABLE)
            elif event.type == pygame.KEYDOWN:
                if control_state['dropdown'] is not None and event.key == pygame.K_ESCAPE:
                    control_state['dropdown'] = None
                    control_state['dropdown_scroll'] = 0
                elif control_state['outfit_name_prompt']:
                    if event.key in [pygame.K_RETURN, pygame.K_KP_ENTER]:
                        if save_named_outfit(control_state['outfit_name_buffer']):
                            control_state['outfit_name_prompt'] = False
                    elif event.key == pygame.K_ESCAPE:
                        control_state['outfit_name_prompt'] = False
                        control_state['outfit_message'] = "Save set cancelled."
                        control_state['outfit_message_until'] = time.time() + 2
                    elif event.key == pygame.K_BACKSPACE:
                        control_state['outfit_name_buffer'] = control_state['outfit_name_buffer'][:-1]
                    elif event.unicode and event.unicode.isprintable():
                        if len(control_state['outfit_name_buffer']) < 32:
                            control_state['outfit_name_buffer'] += event.unicode
                elif control_state['active_text_field']:
                    atf = control_state['active_text_field']
                    if event.key in [pygame.K_RETURN, pygame.K_KP_ENTER]:
                        if control_state['text_buffer']:
                            try:
                                parsed = int(control_state['text_buffer'])
                                min_v, max_v = get_slider_bounds(atf)
                                layout[atf] = max(min_v, min(parsed, max_v)); save_current_layout()
                            except ValueError: pass
                        control_state['active_text_field'] = None
                    elif event.key == pygame.K_BACKSPACE: control_state['text_buffer'] = control_state['text_buffer'][:-1]
                    elif event.unicode in "0123456789-":
                        if control_state.get('just_activated_field'):
                            control_state['text_buffer'] = event.unicode
                            control_state['just_activated_field'] = False
                        else:
                            control_state['text_buffer'] += event.unicode
            elif event.type == pygame.MOUSEBUTTONDOWN:
                raw_mx, raw_my = event.pos
                sx, sy = raw_mx * (DEFAULT_WIDTH / control_state['current_width']), raw_my * (DEFAULT_HEIGHT / control_state['current_height'])
                if not handle_ui_mouse_clicks(sx, sy, s_box_h): control_state['active_text_field'] = None
            elif event.type == pygame.MOUSEWHEEL and control_state['dropdown'] is not None:
                raw_mx, raw_my = pygame.mouse.get_pos()
                sx = raw_mx * (DEFAULT_WIDTH / control_state['current_width'])
                sy = raw_my * (DEFAULT_HEIGHT / control_state['current_height'])
                menu_rect = get_dropdown_rect(control_state['dropdown'])
                if menu_rect.collidepoint(sx, sy):
                    visible_count = (menu_rect.height - 2) // 24
                    max_scroll = max(0, len(get_dropdown_items(control_state['dropdown'])) - visible_count)
                    control_state['dropdown_scroll'] = max(
                        0, min(control_state['dropdown_scroll'] - event.y, max_scroll)
                    )
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if dragging_target: dragging_target = None; save_current_layout()
            elif event.type == pygame.MOUSEMOTION and dragging_target:
                raw_mx, raw_my = event.pos; sx = raw_mx * (DEFAULT_WIDTH / control_state['current_width'])
                if layout['hud_visible']:
                    min_v, max_v = get_slider_bounds(dragging_target)
                    pct = max(0.0, min((sx - 150) / 250, 1.0)); new_val = int(min_v + (pct * (max_v - min_v)))
                    if dragging_target == 'avatar_offset_x':
                        layout['avatar_offset_x'] = new_val
                    elif dragging_target == 'avatar_offset_y':
                        layout['avatar_offset_y'] = new_val
                    else: layout[dragging_target] = new_val
                    if 'hat_' in dragging_target: hat_profiles[get_active_hat_filename().upper()] = get_asset_profile('hat')
                    if 'acc_' in dragging_target: acc_profiles[get_active_acc_filename().upper()] = get_asset_profile('acc')
                    if 'peri_' in dragging_target: peri_profiles[get_active_peri_filename().upper()] = get_asset_profile('peri')
                    save_current_layout()
        if layout_dirty and not state['is_bouncing'] and now_time - last_save_time >= 0.5:
            perform_actual_save()
# ==============================================================================
        # ==========================================================================
        # CODE BLOCK 18 OF 18: MAIN LOOP - AVATAR MOTION, LAYER COMPOSITING & SHUTDOWN
        # ==========================================================================
# ==============================================================================
        canvas.fill(BACKGROUND_PRESETS[layout['active_bg_index']])
        eyes_frame = 'open' if state['eyes_open'] else 'close'
        if (
            kbm_animation_active
            and state['wall_tap_kbm_pose'] is not None
            and now_time < state['wall_tap_until']
        ):
            img_key = state['wall_tap_kbm_pose']
        elif kbm_animation_active:
            if now_time < state['kbm_mouse_tap_until']:
                pose_name = 'lift'
            elif (
                state['kbm_keys_down']
                or (
                    state['kbm_last_keypress_time'] > 0.0
                    and now_time - state['kbm_last_keypress_time'] < KBM_KEYBOARD_ACTIVE_SECONDS
                )
            ):
                pose_name = f"type_{state['kbm_keyboard_side']}"
            else:
                pose_name = 'base'
            img_key = f"{pose_name}_{eyes_frame}"
        elif guitar_animation_active:
            guitar_tap_side = state['guitar_tap_side'] or 'right'
            img_key = GUITAR_REST_POSES[guitar_tap_side][eyes_frame]
            if get_guitar_tap_strength(now_time) >= 0.5:
                img_key = GUITAR_TAP_POSES[guitar_tap_side][eyes_frame]
        else:
            img_key = f"type_{'l' if state['current_arm_state'] == 'left' else 'r'}_{eyes_frame}"
        cow_factor = (GLOBAL_BASES['avatar_scale'] + layout['avatar_scale']) / 100.0
        cached_cow_layer = images.get(img_key, None)
        if cached_cow_layer:
            orig_cw, orig_ch = cached_cow_layer.get_size()
            c_w, c_h = int(orig_cw * cow_factor * 0.40), int(orig_ch * cow_factor * 0.40)
        else: c_w, c_h = int(500 * cow_factor), int(500 * cow_factor)
        base_x = GLOBAL_BASES['avatar_offset_x'] + layout['avatar_offset_x']
        base_y = GLOBAL_BASES['avatar_offset_y'] - layout['avatar_offset_y']
        if state['is_bouncing']:
            state['bounce_x_shifted'] += state['bounce_vx']; state['bounce_y_shifted'] += state['bounce_vy']
            current_absolute_x, current_absolute_y = base_x + state['bounce_x_shifted'], base_y + state['bounce_y_shifted']
            hit_x = current_absolute_x <= 0 or current_absolute_x + c_w >= DEFAULT_WIDTH
            hit_y = current_absolute_y <= 0 or current_absolute_y + c_h >= DEFAULT_HEIGHT
            if current_absolute_x <= 0: state['bounce_vx'] = abs(state['bounce_vx']); state['bounce_x_shifted'] = 0 - base_x
            elif current_absolute_x + c_w >= DEFAULT_WIDTH: state['bounce_vx'] = -abs(state['bounce_vx']); state['bounce_x_shifted'] = DEFAULT_WIDTH - c_w - base_x
            if current_absolute_y <= 0: state['bounce_vy'] = abs(state['bounce_vy']); state['bounce_y_shifted'] = 0 - base_y
            elif current_absolute_y + c_h >= DEFAULT_HEIGHT: state['bounce_vy'] = -abs(state['bounce_vy']); state['bounce_y_shifted'] = DEFAULT_HEIGHT - c_h - base_y
            if hit_x and hit_y:
                set_active_preset(get_next_costume_mode(), persist_selection=False)
            elif hit_x or hit_y:
                start_wall_tap(now_time)
            ox, oy = state['bounce_x_shifted'], state['bounce_y_shifted']
        else: state['bounce_x_shifted'] = state['bounce_y_shifted'] = 0; ox, oy = 0, 0
        cow_blit_x, cow_blit_y = base_x + ox, base_y + oy
        
        frame_adjust_x, frame_adjust_y = get_avatar_frame_adjustment(img_key, cow_factor)
        if layout['mirror_avatar']:
            frame_adjust_x = -frame_adjust_x
        
        # Determine layout layers order condition based on costume set preference
        is_ghost_active = (layout['avatar_skin_mode'] == 'GHOST')

        peri_layer = normalize_asset_layer(layout['peri_layer'])
        peri_behind = peri_layer == 'behind' or (peri_layer == 'normal' and not is_ghost_active)
        peri_overlay = peri_layer == 'normal' and is_ghost_active
        peri_explicit_front = peri_layer == 'front'

        if peri_behind and layout['toggle_peri'] and live_peri_surface:
            fx, fy = layout['peri_offset_x'], layout['peri_offset_y']
            peri_scale_mod = get_asset_scale_factor(layout['peri_scale'])
            p_surf = get_cached_surface(live_peri_surface, max(10, int(live_peri_surface.get_width() * peri_scale_mod * 0.40)), max(10, int(live_peri_surface.get_height() * peri_scale_mod * 0.40)), GLOBAL_BASES['peri_rotation'] + layout['peri_rotation'], flip_x=layout['mirror_peri'])
            canvas.blit(p_surf, (cow_blit_x + fx, cow_blit_y - fy))

        if layout['toggle_acc'] and live_acc_surface and normalize_asset_layer(layout['acc_layer']) == 'behind':
            fx, fy = layout['acc_offset_x'], layout['acc_offset_y']
            acc_scale_mod = get_asset_scale_factor(layout['acc_scale'])
            canvas_blit_acc = get_cached_surface(live_acc_surface, max(10, int(live_acc_surface.get_width() * acc_scale_mod * 0.40)), max(10, int(live_acc_surface.get_height() * acc_scale_mod * 0.40)), GLOBAL_BASES['acc_rotation'] + layout['acc_rotation'], flip_x=layout['mirror_acc'])
            canvas.blit(canvas_blit_acc, (round(cow_blit_x + fx + frame_adjust_x), round(cow_blit_y - fy + frame_adjust_y)))

        if layout['toggle_hat'] and live_hat_surface and normalize_asset_layer(layout['hat_layer']) == 'behind':
            fx, fy = layout['hat_offset_x'], layout['hat_offset_y']
            hat_scale_mod = get_asset_scale_factor(layout['hat_scale'])
            canvas_blit_hat = get_cached_surface(live_hat_surface, max(10, int(live_hat_surface.get_width() * hat_scale_mod * 0.40)), max(10, int(live_hat_surface.get_height() * hat_scale_mod * 0.40)), GLOBAL_BASES['hat_rotation'] + layout['hat_rotation'], flip_x=layout['mirror_hat'])
            canvas.blit(canvas_blit_hat, (round(cow_blit_x + fx + frame_adjust_x), round(cow_blit_y - fy + frame_adjust_y)))

        # --- CORE AVATAR BODY LAYER ---
        if cached_cow_layer: 
            canvas.blit(
                get_cached_surface(cached_cow_layer, c_w, c_h, flip_x=layout['mirror_avatar']),
                (cow_blit_x, cow_blit_y),
            )

        # --- PERIPHERAL FRONT LAYER ---
        if peri_overlay and layout['toggle_peri'] and live_peri_surface:
            fx, fy = layout['peri_offset_x'], layout['peri_offset_y']
            peri_scale_mod = get_asset_scale_factor(layout['peri_scale'])
            p_surf = get_cached_surface(live_peri_surface, max(10, int(live_peri_surface.get_width() * peri_scale_mod * 0.40)), max(10, int(live_peri_surface.get_height() * peri_scale_mod * 0.40)), GLOBAL_BASES['peri_rotation'] + layout['peri_rotation'], flip_x=layout['mirror_peri'])
            canvas.blit(p_surf, (cow_blit_x + fx, cow_blit_y - fy))

        # --- FACE ACCESSORIES ---
        if layout['toggle_acc'] and live_acc_surface and normalize_asset_layer(layout['acc_layer']) == 'normal':
            fx, fy = layout['acc_offset_x'], layout['acc_offset_y']
            acc_scale_mod = get_asset_scale_factor(layout['acc_scale'])
            canvas_blit_acc = get_cached_surface(live_acc_surface, max(10, int(live_acc_surface.get_width() * acc_scale_mod * 0.40)), max(10, int(live_acc_surface.get_height() * acc_scale_mod * 0.40)), GLOBAL_BASES['acc_rotation'] + layout['acc_rotation'], flip_x=layout['mirror_acc'])
            canvas.blit(canvas_blit_acc, (round(cow_blit_x + fx + frame_adjust_x), round(cow_blit_y - fy + frame_adjust_y)))

        # --- HEADGEAR ASSETS ---
        if layout['toggle_hat'] and live_hat_surface and normalize_asset_layer(layout['hat_layer']) == 'normal':
            fx, fy = layout['hat_offset_x'], layout['hat_offset_y']
            hat_scale_mod = get_asset_scale_factor(layout['hat_scale'])
            canvas_blit_hat = get_cached_surface(live_hat_surface, max(10, int(live_hat_surface.get_width() * hat_scale_mod * 0.40)), max(10, int(live_hat_surface.get_height() * hat_scale_mod * 0.40)), GLOBAL_BASES['hat_rotation'] + layout['hat_rotation'], flip_x=layout['mirror_hat'])
            canvas.blit(canvas_blit_hat, (round(cow_blit_x + fx + frame_adjust_x), round(cow_blit_y - fy + frame_adjust_y)))

        # --- FOREGROUND INTERACTIVE HAND SEGMENTS ---
        hands_state_key = f"hands_{'l' if state['current_arm_state'] == 'left' else 'r'}_{'open' if state['eyes_open'] else 'close'}"
        cached_hands_layer = images.get(hands_state_key, None)
        if is_ghost_active and cached_hands_layer:
            orig_hw, orig_hh = cached_hands_layer.get_size(); h_factor = ((GLOBAL_BASES['hands_scale'] + layout['hands_scale']) / 100.0) * cow_factor
            final_hx = cow_blit_x + layout['hands_offset_x']
            final_hy = cow_blit_y - layout['hands_offset_y']
            canvas.blit(get_cached_surface(cached_hands_layer, max(10, int(orig_hw * h_factor * 0.40)), max(10, int(orig_hh * h_factor * 0.40)), flip_x=layout['mirror_hands']), (final_hx, final_hy))

        if peri_explicit_front and layout['toggle_peri'] and live_peri_surface:
            fx, fy = layout['peri_offset_x'], layout['peri_offset_y']
            peri_scale_mod = get_asset_scale_factor(layout['peri_scale'])
            p_surf = get_cached_surface(live_peri_surface, max(10, int(live_peri_surface.get_width() * peri_scale_mod * 0.40)), max(10, int(live_peri_surface.get_height() * peri_scale_mod * 0.40)), GLOBAL_BASES['peri_rotation'] + layout['peri_rotation'], flip_x=layout['mirror_peri'])
            canvas.blit(p_surf, (cow_blit_x + fx, cow_blit_y - fy))

        if layout['toggle_acc'] and live_acc_surface and normalize_asset_layer(layout['acc_layer']) == 'front':
            fx, fy = layout['acc_offset_x'], layout['acc_offset_y']
            acc_scale_mod = get_asset_scale_factor(layout['acc_scale'])
            canvas_blit_acc = get_cached_surface(live_acc_surface, max(10, int(live_acc_surface.get_width() * acc_scale_mod * 0.40)), max(10, int(live_acc_surface.get_height() * acc_scale_mod * 0.40)), GLOBAL_BASES['acc_rotation'] + layout['acc_rotation'], flip_x=layout['mirror_acc'])
            canvas.blit(canvas_blit_acc, (round(cow_blit_x + fx + frame_adjust_x), round(cow_blit_y - fy + frame_adjust_y)))

        if layout['toggle_hat'] and live_hat_surface and normalize_asset_layer(layout['hat_layer']) == 'front':
            fx, fy = layout['hat_offset_x'], layout['hat_offset_y']
            hat_scale_mod = get_asset_scale_factor(layout['hat_scale'])
            canvas_blit_hat = get_cached_surface(live_hat_surface, max(10, int(live_hat_surface.get_width() * hat_scale_mod * 0.40)), max(10, int(live_hat_surface.get_height() * hat_scale_mod * 0.40)), GLOBAL_BASES['hat_rotation'] + layout['hat_rotation'], flip_x=layout['mirror_hat'])
            canvas.blit(canvas_blit_hat, (round(cow_blit_x + fx + frame_adjust_x), round(cow_blit_y - fy + frame_adjust_y)))
                
        draw_ui_controls(canvas)
        if control_state['current_width'] == DEFAULT_WIDTH and control_state['current_height'] == DEFAULT_HEIGHT:
            screen.blit(canvas, (0, 0))
        else:
            scaled_canvas = pygame.transform.smoothscale(canvas, (control_state['current_width'], control_state['current_height']))
            screen.blit(scaled_canvas, (0, 0))
        pygame.display.flip()
    if state['is_bouncing']: end_afk_bounce()
    perform_actual_save()
    pygame.quit()

if __name__ == "__main__":
    main()
