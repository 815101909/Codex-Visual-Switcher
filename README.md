# Codex-Visual-Switcher

一个本地桌面 GUI，用来管理多套 Codex 档案，并在它们之间快速切换。

每个档案会单独保存一对文件：

- `config.toml`
- `auth.json`

这些档案会保存在程序目录下的 `profiles/<档案ID>/` 中。  
当你点击“切换生效”时，程序会把选中档案里的这两个文件覆盖到当前的 `~/.codex/` 目录。

## 功能

- 管理多套 Codex 档案
- 每套档案独立保存 `config.toml` 和 `auth.json`
- 支持新建空白档案
- 支持从当前 `~/.codex` 导入一套现有配置后再保存成档案
- 支持编辑已有档案并重新保存
- 支持删除档案
- 切换档案时同时更新当前目录下的：
  - `config.toml`
  - `auth.json`
- 切换前自动备份当前 `~/.codex` 里的旧文件

## 运行方式

Windows：

```bat
cd codex-visual-switcher
run.bat
```

或者：

```bat
cd codex-visual-switcher
python app.py
```

## 使用方法

1. 打开程序，确认顶部“当前生效目录”是你的 `.codex` 目录。
2. 点击“导入当前”，把现有 `config.toml` 和 `auth.json` 读到编辑区。
3. 填一个“档案 ID”，点击“保存档案”。
4. 在左侧选中这个档案，点击“切换生效”。

之后新增别的配置时也是同样流程：

1. 新建空白档案，或者先导入当前配置。
2. 修改编辑区里的 `config.toml` / `auth.json`。
3. 保存成一个新档案。
4. 在左侧选中后切换生效。

## 档案目录结构

```text
codex-visual-switcher/
  profiles/
    work/
      config.toml
      auth.json
    personal/
      config.toml
      auth.json
```

## 说明

- “保存档案”只会保存到程序自己的 `profiles/` 目录，不会立刻改动 `~/.codex`
- “切换生效”才会真正覆盖当前生效文件
- 如果当前 `~/.codex` 的内容和选中档案完全相同，程序会跳过重复写入
