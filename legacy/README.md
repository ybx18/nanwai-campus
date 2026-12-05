# legacy/

历史版本的建模脚本与元数据，**不再维护**，不要拿来做数据源。

当前线上版本只由 `build_v4.py` 生成，产物是 `campus_v4.glb` 和 `campus_v4_meta.json`。

| 文件 | 说明 |
| --- | --- |
| `build_campus.py` | v1，最早的整校建模脚本 |
| `build_v2.py` | v2 |
| `build_v3.py` | v3，v4 就是在它基础上改出来的 |
| `build_v3_backup.py` | v3 的备份，git 本身已记录历史 |
| `campus_site.py` | 早期试排的总平面草图，与实际 GLB 不一致 |
| `patch_v4.py` | 从 v3 生成 v4 的一次性补丁脚本，路径硬编码在作者本机 |
| `campus_v2_meta.json` / `campus_v3_meta.json` | 对应版本楼栋清单 |

需要复现历史版本时再翻这里。改总平面请动 `layout/`，改建模请动 `build_v4.py`。
