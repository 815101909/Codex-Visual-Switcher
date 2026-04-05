from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import tomllib
from pathlib import Path
from typing import Any


APP_DIR = Path(__file__).resolve().parent
PROFILES_DIR = APP_DIR / "profiles"
DEFAULT_TARGET_DIR = Path.home() / ".codex"
DEFAULT_CONFIG_PATH = DEFAULT_TARGET_DIR / "config.toml"
DEFAULT_AUTH_PATH = DEFAULT_TARGET_DIR / "auth.json"
SETTINGS_PATH = APP_DIR / ".codex-visual-switcher.json"
PROFILE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class CodexConfigError(Exception):
    """Raised when a profile or Codex config pair cannot be read or updated."""


def expand_path(value: str | Path | None, default: Path | None = None) -> Path:
    raw = str(value or default or DEFAULT_TARGET_DIR)
    return Path(os.path.expandvars(os.path.expanduser(raw))).resolve()


def default_settings() -> dict[str, Any]:
    return {
        "target_codex_dir": str(DEFAULT_TARGET_DIR),
        "last_profile_id": None,
    }


def load_settings() -> dict[str, Any]:
    settings = default_settings()
    if not SETTINGS_PATH.exists():
        return settings

    try:
        with SETTINGS_PATH.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return settings

    if isinstance(loaded, dict):
        settings.update(loaded)

    target_codex_dir = settings.get("target_codex_dir")
    if not target_codex_dir:
        old_config_path = settings.get("codex_config_path")
        if old_config_path:
            settings["target_codex_dir"] = str(expand_path(old_config_path, DEFAULT_CONFIG_PATH).parent)
        else:
            settings["target_codex_dir"] = str(DEFAULT_TARGET_DIR)

    return settings


def save_settings(settings: dict[str, Any]) -> None:
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with SETTINGS_PATH.open("w", encoding="utf-8") as handle:
        json.dump(settings, handle, indent=2, ensure_ascii=False)


def remember_target_dir(target_codex_dir: str | Path) -> None:
    settings = load_settings()
    settings["target_codex_dir"] = str(expand_path(target_codex_dir, DEFAULT_TARGET_DIR))
    save_settings(settings)


def ensure_profiles_dir() -> Path:
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    return PROFILES_DIR


def get_target_paths(target_codex_dir: str | Path | None = None) -> tuple[Path, Path, Path]:
    settings = load_settings()
    target_dir = expand_path(target_codex_dir or settings.get("target_codex_dir"), DEFAULT_TARGET_DIR)
    return target_dir, target_dir / "config.toml", target_dir / "auth.json"


def default_config_template() -> str:
    return (
        'model_provider = "OpenAI"\n'
        'model = "gpt-5.4"\n'
        'review_model = "gpt-5.4"\n'
        'model_reasoning_effort = "xhigh"\n'
        "disable_response_storage = true\n"
        'network_access = "enabled"\n'
        "windows_wsl_setup_acknowledged = true\n"
        "model_context_window = 1000000\n"
        "model_auto_compact_token_limit = 900000\n"
        "\n"
        "[model_providers.OpenAI]\n"
        'name = "OpenAI"\n'
        'base_url = "https://beecode.cc"\n'
        'wire_api = "responses"\n'
        "requires_openai_auth = true\n"
        "\n"
        "[windows]\n"
        'sandbox = "elevated"\n'
    )


def default_auth_template() -> str:
    return '{\n  "OPENAI_API_KEY": "sk-your-key"\n}\n'


def normalize_text(raw_text: str | None, empty_default: str = "") -> str:
    text = (raw_text or "").replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    if not text.strip():
        return empty_default
    if not text.endswith("\n"):
        text += "\n"
    return text


def read_optional_text(path: str | Path, empty_default: str = "") -> str:
    file_path = expand_path(path)
    if not file_path.exists():
        return empty_default

    try:
        return normalize_text(file_path.read_text(encoding="utf-8"), empty_default)
    except OSError as exc:
        raise CodexConfigError(f"读取文件失败: {file_path}\n{exc}") from exc


def create_backup(path: str | Path) -> Path:
    source = expand_path(path)
    if not source.exists():
        raise CodexConfigError(f"无法备份不存在的文件: {source}")

    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = source.with_name(f"{source.name}.bak-{stamp}")
    shutil.copy2(source, backup)
    return backup


def write_text_file(path: str | Path, content: str, create_file_backup: bool = False) -> dict[str, Any]:
    target = expand_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    normalized_content = normalize_text(content)
    existed = target.exists()
    current_content = read_optional_text(target) if existed else None

    if existed and current_content == normalized_content:
        return {
            "changed": False,
            "created": False,
            "backup_path": None,
            "path": str(target),
        }

    backup_path = create_backup(target) if existed and create_file_backup else None
    try:
        with target.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(normalized_content)
    except OSError as exc:
        raise CodexConfigError(f"写入文件失败: {target}\n{exc}") from exc

    return {
        "changed": True,
        "created": not existed,
        "backup_path": backup_path,
        "path": str(target),
    }


def validate_profile_id(profile_id: str) -> str:
    clean_id = profile_id.strip()
    if not clean_id:
        raise CodexConfigError("档案 ID 不能为空。")
    if not PROFILE_ID_RE.fullmatch(clean_id):
        raise CodexConfigError("档案 ID 只允许字母、数字、点、下划线和横线，且必须以字母或数字开头。")
    return clean_id


def validate_config_text(config_text: str) -> tuple[str, dict[str, Any]]:
    normalized = normalize_text(config_text)
    if not normalized.strip():
        raise CodexConfigError("config.toml 不能为空。")

    try:
        parsed = tomllib.loads(normalized)
    except tomllib.TOMLDecodeError as exc:
        raise CodexConfigError(f"config.toml 格式不正确:\n{exc}") from exc

    if not isinstance(parsed, dict):
        raise CodexConfigError("config.toml 顶层结构不正确。")

    return normalized, parsed


def validate_auth_text(auth_text: str) -> tuple[str, dict[str, Any]]:
    normalized = normalize_text(auth_text, "{}\n")

    try:
        parsed = json.loads(normalized)
    except json.JSONDecodeError as exc:
        raise CodexConfigError(f"auth.json 格式不正确:\n{exc}") from exc

    if not isinstance(parsed, dict):
        raise CodexConfigError("auth.json 顶层必须是 JSON 对象。")

    return normalized, parsed


def mask_key(api_key: str | None) -> str:
    if not api_key:
        return "--"
    if len(api_key) <= 12:
        return api_key
    return f"{api_key[:6]}...{api_key[-4:]}"


def summarize_pair(config_text: str, auth_text: str) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "model_provider": "--",
        "model": "--",
        "provider_count": 0,
        "auth_key_preview": "--",
        "config_status": "未找到 config.toml",
        "auth_status": "未找到 auth.json",
    }

    if config_text.strip():
        try:
            config_data = tomllib.loads(normalize_text(config_text))
            providers = config_data.get("model_providers")
            provider_count = len(providers) if isinstance(providers, dict) else 0
            summary["model_provider"] = str(config_data.get("model_provider") or "--")
            summary["model"] = str(config_data.get("model") or "--")
            summary["provider_count"] = provider_count
            summary["config_status"] = f"config.toml 正常，provider 数量: {provider_count}"
        except tomllib.TOMLDecodeError as exc:
            summary["config_status"] = f"config.toml 解析失败: {exc}"

    if auth_text.strip():
        try:
            auth_data = json.loads(normalize_text(auth_text, "{}\n"))
            if isinstance(auth_data, dict):
                summary["auth_key_preview"] = mask_key(str(auth_data.get("OPENAI_API_KEY") or ""))
                summary["auth_status"] = "auth.json 正常"
            else:
                summary["auth_status"] = "auth.json 顶层不是对象"
        except json.JSONDecodeError as exc:
            summary["auth_status"] = f"auth.json 解析失败: {exc}"

    return summary


def _profile_paths(profile_id: str) -> tuple[Path, Path, Path]:
    clean_id = validate_profile_id(profile_id)
    profile_dir = ensure_profiles_dir() / clean_id
    return profile_dir, profile_dir / "config.toml", profile_dir / "auth.json"


def _profile_record(profile_dir: Path, current_config_text: str, current_auth_text: str) -> dict[str, Any]:
    config_path = profile_dir / "config.toml"
    auth_path = profile_dir / "auth.json"
    config_text = read_optional_text(config_path)
    auth_text = read_optional_text(auth_path)
    summary = summarize_pair(config_text, auth_text)

    return {
        "profile_id": profile_dir.name,
        "profile_dir": str(profile_dir),
        "config_path": str(config_path),
        "auth_path": str(auth_path),
        "config_exists": config_path.exists(),
        "auth_exists": auth_path.exists(),
        "model_provider": summary["model_provider"],
        "model": summary["model"],
        "provider_count": summary["provider_count"],
        "auth_key_preview": summary["auth_key_preview"],
        "config_status": summary["config_status"],
        "auth_status": summary["auth_status"],
        "is_active_match": (
            bool(config_text or auth_text)
            and normalize_text(config_text) == normalize_text(current_config_text)
            and normalize_text(auth_text, "{}\n") == normalize_text(current_auth_text, "{}\n")
        ),
    }


def load_state(target_codex_dir: str | Path | None = None) -> dict[str, Any]:
    settings = load_settings()
    target_dir, config_path, auth_path = get_target_paths(target_codex_dir or settings.get("target_codex_dir"))
    current_config_text = read_optional_text(config_path)
    current_auth_text = read_optional_text(auth_path, "{}\n" if auth_path.exists() else "")
    current_summary = summarize_pair(current_config_text, current_auth_text)

    profiles: list[dict[str, Any]] = []
    for profile_dir in sorted(ensure_profiles_dir().iterdir(), key=lambda item: item.name.lower()):
        if profile_dir.is_dir():
            profiles.append(_profile_record(profile_dir, current_config_text, current_auth_text))

    active_profile_id = None
    for profile in profiles:
        if profile["is_active_match"]:
            active_profile_id = profile["profile_id"]
            break

    return {
        "target_dir": str(target_dir),
        "config_path": str(config_path),
        "auth_path": str(auth_path),
        "target_dir_exists": target_dir.exists(),
        "active_profile_id": active_profile_id,
        "current_model_provider": current_summary["model_provider"],
        "current_model": current_summary["model"],
        "current_auth_key_preview": current_summary["auth_key_preview"],
        "current_config_status": current_summary["config_status"],
        "current_auth_status": current_summary["auth_status"],
        "profiles": profiles,
    }


def load_profile(profile_id: str) -> dict[str, Any]:
    profile_dir, config_path, auth_path = _profile_paths(profile_id)
    if not profile_dir.exists():
        raise CodexConfigError(f"未找到档案: {profile_id}")

    config_text = read_optional_text(config_path)
    auth_text = read_optional_text(auth_path, "{}\n" if auth_path.exists() else "")
    summary = summarize_pair(config_text, auth_text)

    return {
        "profile_id": profile_dir.name,
        "profile_dir": str(profile_dir),
        "config_path": str(config_path),
        "auth_path": str(auth_path),
        "config_text": config_text or default_config_template(),
        "auth_text": auth_text or default_auth_template(),
        "model_provider": summary["model_provider"],
        "model": summary["model"],
        "provider_count": summary["provider_count"],
        "auth_key_preview": summary["auth_key_preview"],
        "config_status": summary["config_status"],
        "auth_status": summary["auth_status"],
    }


def load_current_files(target_codex_dir: str | Path | None = None) -> dict[str, Any]:
    target_dir, config_path, auth_path = get_target_paths(target_codex_dir)
    config_text = read_optional_text(config_path)
    auth_text = read_optional_text(auth_path, "{}\n" if auth_path.exists() else "")

    if not config_text and not auth_text:
        raise CodexConfigError(f"当前目录里还没有 config.toml 或 auth.json:\n{target_dir}")

    summary = summarize_pair(config_text, auth_text)
    return {
        "target_dir": str(target_dir),
        "config_path": str(config_path),
        "auth_path": str(auth_path),
        "config_text": config_text or default_config_template(),
        "auth_text": auth_text or default_auth_template(),
        "model_provider": summary["model_provider"],
        "model": summary["model"],
        "provider_count": summary["provider_count"],
        "auth_key_preview": summary["auth_key_preview"],
        "config_status": summary["config_status"],
        "auth_status": summary["auth_status"],
    }


def save_profile(profile_id: str, config_text: str, auth_text: str) -> dict[str, Any]:
    clean_id = validate_profile_id(profile_id)
    normalized_config, _ = validate_config_text(config_text)
    normalized_auth, _ = validate_auth_text(auth_text)
    profile_dir, config_path, auth_path = _profile_paths(clean_id)
    profile_dir.mkdir(parents=True, exist_ok=True)

    config_result = write_text_file(config_path, normalized_config, create_file_backup=False)
    auth_result = write_text_file(auth_path, normalized_auth, create_file_backup=False)

    settings = load_settings()
    settings["last_profile_id"] = clean_id
    save_settings(settings)

    return {
        "profile_id": clean_id,
        "profile_dir": str(profile_dir),
        "config_path": str(config_path),
        "auth_path": str(auth_path),
        "config_changed": bool(config_result["changed"]),
        "auth_changed": bool(auth_result["changed"]),
        "changed": bool(config_result["changed"] or auth_result["changed"]),
    }


def switch_profile(profile_id: str, target_codex_dir: str | Path | None = None) -> dict[str, Any]:
    profile = load_profile(profile_id)
    normalized_config, _ = validate_config_text(profile["config_text"])
    normalized_auth, _ = validate_auth_text(profile["auth_text"])
    target_dir, target_config_path, target_auth_path = get_target_paths(target_codex_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    config_result = write_text_file(target_config_path, normalized_config, create_file_backup=True)
    auth_result = write_text_file(target_auth_path, normalized_auth, create_file_backup=True)

    settings = load_settings()
    settings["target_codex_dir"] = str(target_dir)
    settings["last_profile_id"] = profile_id
    save_settings(settings)

    return {
        "profile_id": profile_id,
        "target_dir": str(target_dir),
        "config_path": str(target_config_path),
        "auth_path": str(target_auth_path),
        "config_backup": _result_backup_label(config_result),
        "auth_backup": _result_backup_label(auth_result),
        "config_changed": bool(config_result["changed"]),
        "auth_changed": bool(auth_result["changed"]),
    }


def delete_profile(profile_id: str) -> dict[str, Any]:
    clean_id = validate_profile_id(profile_id)
    profile_dir, _, _ = _profile_paths(clean_id)
    if not profile_dir.exists():
        raise CodexConfigError(f"未找到档案: {clean_id}")

    shutil.rmtree(profile_dir)
    return {
        "profile_id": clean_id,
        "profile_dir": str(profile_dir),
    }


def _result_backup_label(result: dict[str, Any]) -> str:
    backup_path = result.get("backup_path")
    if backup_path:
        return str(backup_path)
    if result.get("created"):
        return "(目标文件原本不存在，无备份)"
    if result.get("changed"):
        return "(已覆盖写入，未额外备份)"
    return "(内容相同，未重复写入)"
