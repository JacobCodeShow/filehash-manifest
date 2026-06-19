# filehash-manifest

一个跨平台的 MD5 checklist 工具，首版以 Python 3 CLI 形式提供，目标覆盖 Windows 与主流 Linux 发行版。

## 功能

1. 扫描指定目录并生成 manifest JSON。
2. 按 manifest 校验目录内容。
3. 校验单个文件，支持显式传 checksum。
4. 校验单个文件，支持从 manifest 中查找 checksum。
5. 以树状视图保留目录层级展示。
6. 对额外文件只提示，不判失败。

## 运行要求

1. Python 3.9 及以上。
2. 仅使用标准库，无第三方依赖。
3. Linux 推荐使用 `python3`。
4. Windows 推荐使用 `py -3` 或本机已配置的 `python`。

## 两种使用方式

1. 源码模式：开发者或运维人员本机有 Python，直接运行 `filehash_manifest.py`。
2. 发行模式：最终用户直接运行打包后的可执行文件，不需要预装 Python。

如果你的目标是“开箱即用”，应优先使用发行模式。

如果你的目标是“自动化发布”，请先看 [docs/release-automation.md](docs/release-automation.md)。这份文档定义了基于当前 `build_release.py` 的 CI/CD 发布路径。

当前仓库也已经补了一份可直接使用的 GitHub Actions workflow，见 [.github/workflows/release.yml](.github/workflows/release.yml)。

如果你使用 `workflow_dispatch` 手动触发，还可以显式选择 Linux 构建基线：

1. `ubuntu-20.04`
2. `ubuntu-22.04`
3. `ubuntu-24.04`

## 文件说明

1. [filehash_manifest.py](filehash_manifest.py)：主脚本。
2. [docs/design.md](docs/design.md)：设计文档。
3. [docs/release-automation.md](docs/release-automation.md)：自动化发布方案。
4. [tests/test_filehash_manifest.py](tests/test_filehash_manifest.py)：CLI 自测。
5. [build_release.py](build_release.py)：本机打包入口，用于生成发行版。
6. [validate_linux_release.py](validate_linux_release.py)：本地 Linux AppImage 构建与验证脚本。
7. [install_appimagetool.py](install_appimagetool.py)：本地下载 `appimagetool` 的辅助脚本。
8. [build_linux_compat_release.py](build_linux_compat_release.py)：基于低 glibc 基线容器的 Linux 兼容构建脚本。
9. [validate_ubuntu_appimage.py](validate_ubuntu_appimage.py)：在 Ubuntu 容器里直接启动 AppImage 的本地验证脚本。
10. [generate_release_notes.py](generate_release_notes.py)：release notes 生成脚本。
11. [requirements-build.txt](requirements-build.txt)：打包依赖。
12. [VERSION](VERSION)：默认版本号来源。
13. [.github/workflows/release.yml](.github/workflows/release.yml)：GitHub Actions 自动化发布 workflow。
14. [docs/github-project.md](docs/github-project.md)：GitHub 项目名称、描述与首版提交建议。
15. [CONTRIBUTING.md](CONTRIBUTING.md)：贡献与提交流程说明。

## 快速开始

查看帮助：

```bash
python3 filehash_manifest.py --help
```

Windows 示例：

```powershell
py -3 filehash_manifest.py --help
```

## 发行模式：生成开箱即用版本

先安装打包依赖：

```bash
python3 -m pip install -r requirements-build.txt
```

然后执行打包：

```bash
python3 build_release.py
```

说明：`build_release.py` 无参数时会先打印帮助信息，然后继续按默认参数执行打包流程。

如果你要在 Linux 上额外生成 `.AppImage`，可以这样执行：

```bash
python3 build_release.py --appimage
```

注意：这条命令适合“当前宿主机版本自己用”的 AppImage。它不保证能回退兼容 Ubuntu 20.04。

如果你要的是“Ubuntu 20.04 可运行”的 `.AppImage`，请改用：

```bash
python3 build_linux_compat_release.py --version 0.1.0
```

这条命令会在 `glibc 2.31` 基线容器里构建，再把产物输出到：

```bash
release-ubuntu20.04/
```

如果你只想提前准备 `appimagetool`，可以单独执行：

```bash
python3 install_appimagetool.py
```

默认会下载到 `.tools/` 目录并自动赋予可执行权限。

Windows 示例：

```powershell
py -3 -m pip install -r requirements-build.txt
py -3 build_release.py
```

如果要显式指定版本号：

```bash
python3 build_release.py --version 0.1.0
```

默认会生成：

1. `release/filehash-manifest-<platform-tag>/`
2. `release/filehash-manifest-<platform-tag>.zip`
3. Linux 下如果启用 `--appimage`，还会生成 `release/filehash-manifest-<platform-tag>.AppImage`

bundle 内包含：

1. 打包后的可执行文件。
2. `README.md`。
3. `docs/design.md`。
4. `RUN.txt`。
5. `build-info.json`。

最终用户只需要拿到这个目录或 zip 解压后的可执行文件即可运行，不需要再安装 Python。

注意：

1. Windows 可执行文件需要在 Windows 上构建。
2. Linux 可执行文件需要在 Linux 上构建。
3. 如果你要同时覆盖 Windows 和 Linux，需要分别在对应平台各构建一份发行物。
4. Linux 不同发行版之间仍可能存在运行时兼容差异，建议在你要支持的最老基线环境上打包。
5. `.AppImage` 需要 Linux 构建环境上可用的 `appimagetool`。
6. `build_release.py --appimage` 在本地找不到 `appimagetool` 时会自动下载到 `.tools/`。
7. 在 CI 中仍然可以显式下载 `appimagetool.AppImage`，也可以依赖自动下载逻辑。

当前推荐的 Linux 兼容策略：

1. 在 glibc 2.31 基线环境里构建 Linux 发行物，目标覆盖 Ubuntu 20.04。
2. 在 `ubuntu:20.04`、`ubuntu:22.04`、`ubuntu:24.04` 容器里分别做 `.AppImage --help` 实际启动验证。
3. 不把“最新 Ubuntu 能运行”误当成“所有近几代 Ubuntu 都能运行”。

当前推荐的兼容构建命令：

```bash
python3 build_linux_compat_release.py --version 0.1.0
```

这个脚本默认使用 `python:3.11-bullseye` 容器镜像来获得 `glibc 2.31` 基线。

已经验证过：用这条路径生成的 `.AppImage` 可以在 `ubuntu:20.04` 容器内成功执行 `--help`。

本地 Linux 一键验证 AppImage 构建链：

```bash
python3 validate_linux_release.py
```

这个脚本会：

1. 调用 `build_release.py --appimage`
2. 检查 bundle、zip、AppImage 是否生成
3. 对 bundle 内二进制和 AppImage 运行 `--help` 做 smoke test
4. 如果本机没有 `appimagetool`，会自动下载后继续验证

如果你已经有了 `.AppImage`，只想单独验证它能否在 Ubuntu 容器里启动，可以执行：

```bash
python3 validate_ubuntu_appimage.py --ubuntu 20.04
```

如果不指定 `--ubuntu`，默认会验证：

1. `ubuntu:20.04`
2. `ubuntu:22.04`
3. `ubuntu:24.04`

子命令本身如果不带参数，也会直接输出该子命令的帮助信息，例如：

```bash
python3 filehash_manifest.py generate
```

生成 manifest：

```bash
python3 filehash_manifest.py generate \
  --dir ./data \
  --format both \
  --include-root-path
```

如果不传 `--output`，默认会在当前目录生成 `<目录名>.manifest.json`。

如果扫描过程中出现读取错误，命令会返回失败，并且不会写出部分成功的 manifest 文件。

也兼容简写：

```bash
python3 filehash_manifest.py --generate ./data
```

也支持查看子命令帮助：

```bash
python3 filehash_manifest.py generate -h
python3 filehash_manifest.py verify-manifest -h
python3 filehash_manifest.py verify-file -h
```

按 manifest 校验目录：

```bash
python3 filehash_manifest.py verify-manifest \
  --dir ./data \
  --manifest ./manifest.json
```

校验单个文件，直接给 checksum：

```bash
python3 filehash_manifest.py verify-file \
  --file ./data/example.txt \
  --checksum d41d8cd98f00b204e9800998ecf8427e
```

校验单个文件，从 manifest 查 checksum：

```bash
python3 filehash_manifest.py verify-file \
  --file ./data/example.txt \
  --manifest ./manifest.json \
  --root-dir ./data
```

说明：如果 manifest 生成时没有带 `--include-root-path`，单文件按 manifest 校验时通常需要显式传 `--root-dir`。

如果你希望 manifest 自身携带足够的路径上下文，推荐生成时带上：

```bash
python3 filehash_manifest.py generate \
  --dir ./data \
  --include-root-path
```

## 推荐用法

最稳妥的工作流：

1. 生成清单时使用 `--include-root-path`。
2. 校验目录时只用 `verify-manifest`。
3. 校验单个文件时，优先使用 `--manifest` 加 `--root-dir`，避免路径歧义。
4. 发现 `EXTRA` 时，由人工确认是否重新生成清单。

如果是给其他人分发，推荐流程：

1. 先在目标平台执行 `build_release.py`。
2. 把 `release/` 里的 zip 或解压目录交付给最终用户。
3. 用户只运行二进制，不直接操作 Python 源码。
4. Linux 用户如果需要更接近桌面分发形态，优先交付 `.AppImage`。

如果是自动化发版，推荐流程：

1. 通过 Git tag 触发 [.github/workflows/release.yml](.github/workflows/release.yml)。
2. Windows 产出免安装 `.exe` 发布包。
3. Linux 默认通过 `build_linux_compat_release.py` 在 `glibc 2.31` 基线环境里产出 zip 与 `.AppImage`。
4. Linux 再在 `ubuntu:20.04`、`ubuntu:22.04`、`ubuntu:24.04` 容器里做兼容性启动验证。
5. release notes 由 `generate_release_notes.py` 生成。

如果是手动触发：

1. 可以覆盖 `release_version`。
2. 可以覆盖 `linux_build_runner`，把 Linux 构建基线临时切到 22.04 或 24.04 做对比验证。

当前状态：

1. 本地 Linux `.AppImage` 构建与 `--help` smoke test 已实际跑通。
2. workflow 已补上版本号解析、artifact 命名校验和自动 release notes 发布。

## 输出规则

目录校验会输出这几类结果：

1. `MATCH`：文件存在且 checksum 一致。
2. `MISMATCH`：文件存在但 checksum 不一致。
3. `MISSING`：manifest 中存在但目录中缺失。
4. `EXTRA`：目录中存在但 manifest 中不存在。
5. `ERROR`：读取或处理失败。

`EXTRA` 的含义是“目录中出现了清单之外的新文件”。它会被打印出来，但不会导致命令失败。

说明：

1. `MATCH` 只保留在 `SUMMARY` 统计中，不逐条打印。
2. 逐条打印的只有 `MISMATCH`、`MISSING`、`EXTRA` 和 `ERROR`。
3. 单文件校验仍会直接打印 `MATCH` 或 `MISMATCH`。

## GitHub 项目信息

推荐仓库名：

1. `filehash-manifest`

推荐 GitHub 简短描述：

`Cross-platform file hash manifest CLI with Windows standalone builds and Linux AppImage releases.`

更完整的 GitHub 项目信息建议见 [docs/github-project.md](docs/github-project.md)。

如果准备公开协作，贡献约定见 [CONTRIBUTING.md](CONTRIBUTING.md)。

退出码规则：

1. 存在 `MISMATCH`、`MISSING` 或 `ERROR` 时返回非 0。
2. 只有 `MATCH` 和 `EXTRA` 时返回 0。

## Manifest 结构

manifest 内始终保留 `files` 作为校验主数据，同时可选生成 `tree` 视图。

```json
{
  "metadata": {
    "schema_version": "1.0",
    "tool_name": "filehash-manifest",
    "tool_version": "0.1.0",
    "algorithm": "md5",
    "generated_at": "2026-06-19T00:00:00Z",
    "path_style": "posix",
    "root_path": "/path/to/source"
  },
  "files": {
    "sub/file.txt": {
      "checksum": "591785b794601e212b260e25925636fd",
      "size": 6
    }
  },
  "tree": {
    "sub": {
      "file.txt": {
        "checksum": "591785b794601e212b260e25925636fd",
        "size": 6
      }
    }
  }
}
```

字段说明：

1. `files` 是实际校验时使用的主数据。
2. `tree` 是为了保留目录层级、便于人工查看的展示视图。
3. `path_style` 固定为 `posix`，表示 manifest 内统一使用 `/` 分隔符。
4. `root_path` 只有在传入 `--include-root-path` 时才会写入。

## 排除规则

可通过重复传入 `--exclude` 使用 glob 规则排除文件，例如：

```bash
python3 filehash_manifest.py generate \
  --dir ./data \
  --output ./manifest.json \
  --exclude '*.log' \
  --exclude 'cache/*'
```

## 当前限制

1. 当前只支持 MD5。
2. 当前不会跟随符号链接。
3. 当前不提供 TUI，仍是 CLI 工具。
4. 当前不会自动更新 manifest；发现 `EXTRA` 后需要你自行决定是否重新生成。
5. 当前不会在一台机器上同时产出 Windows 和 Linux 的原生可执行文件。
6. `.AppImage` 目前只在 Linux 上构建。

## License

本项目当前使用 [LICENSE](LICENSE) 中定义的 MIT License。

## 自测

运行标准库 unittest：

```bash
python3 -m unittest tests.test_filehash_manifest
```

只验证打包入口语法和帮助信息：

```bash
python3 build_release.py --help
python3 -m py_compile build_release.py
```

只验证 release notes 生成脚本：

```bash
python3 generate_release_notes.py --help
python3 generate_release_notes.py --version 0.1.0
```