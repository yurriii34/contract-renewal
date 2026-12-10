# SPDX-License-Identifier: MIT
"""配置加载：唯一读取仓库根 config.yaml，提供只读访问。"""
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG_PATH = ROOT / "config.yaml"
_cache = None


def load_config():
    """加载配置。配置文件缺失/格式错误直接抛错，拒绝以空配置启动。"""
    global _cache
    if _cache is not None:
        return _cache
    if not CONFIG_PATH.exists():
        raise RuntimeError("config.yaml 缺失，拒绝以空配置启动")
    with CONFIG_PATH.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise RuntimeError("config.yaml 格式错误，顶层必须是映射")
    _cache = data
    return _cache


def get(section, key, default=None):
    """按 section.key 读取配置项，段缺失返回 default。"""
    return load_config().get(section, {}).get(key, default)


def set_runtime(section, key, value):
    """仅改内存态（试点清单锁定演示用），不写回文件。"""
    load_config().setdefault(section, {})[key] = value
