# AI漫剧工作流说明

这是一个面向 `Dify` 的 AI 漫剧生产样例目录，适合先跑通“剧情生成 -> 分镜生成 -> 图像提示词 -> 台词/旁白 -> 文生图 -> TTS -> 本地合成视频”这一整条链路。

目录里已经包含：

- 1 份可导入的 Dify 工作流
- 4 份可作为知识库上传的设定文件
- 1 个本地阿里云媒体服务脚本，用于接工作流后的图片、音频和视频合成
- 1 个生成后的 `mp4` 样例，方便直接查看输出效果

## 目录结构

```text
.
├── AI漫剧工作流-基础可导入版.yml
├── urban_mystery_ep001.mp4
├── aliyun_media_service.py
├── 知识库上传说明.md
├── 角色库-林夏.md
├── 世界观库-都市悬疑.md
├── 画风规范库-日系漫画冷色都市.md
└── 平台规则库-抖音短剧.md
```

## 效果样例

仓库内已附带 1 个可直接查看的样例视频：

- [urban_mystery_ep001.mp4](./urban_mystery_ep001.mp4)

当前样例基础信息：

- 时长约 `20.6` 秒
- 分辨率 `1280x720`
- 视频编码 `H.264`
- 音频编码 `AAC`

这个文件适合用于：

- 快速确认工作流最终输出的大致风格
- 给协作者或客户直观看效果
- 对照检查本地环境跑出的成片是否正常

## 文件用途

### 1. 工作流文件

`AI漫剧工作流-基础可导入版.yml`

这是主工作流，核心流程大致如下：

1. 输入项目参数
2. 整理创作任务 `build_creative_brief`
3. 检索知识库 `retrieve_knowledge`
4. 生成剧情大纲 `generate_outline`
5. 提取大纲字段 `extract_outline`
6. 生成分镜 `generate_storyboard`
7. 清洗分镜 JSON `normalize_storyboard`
8. 逐镜头生成图像提示词和台词 `iterate_scenes`
9. 汇总为最终项目 JSON `finish_project`
10. 调用本地 HTTP 服务生成图片、音频并合成视频

工作流当前使用的是通义插件与 `qwen-plus-latest` 模型，知识检索节点也依赖通义侧的重排能力。

### 2. 知识库文件

以下 4 个文件可以直接上传到 Dify 知识库：

- `角色库-林夏.md`
- `世界观库-都市悬疑.md`
- `画风规范库-日系漫画冷色都市.md`
- `平台规则库-抖音短剧.md`

它们分别约束：

- 主角设定
- 世界观和悬疑边界
- 视觉风格和镜头风格
- 短视频平台节奏与风险控制

### 3. 本地媒体服务

`aliyun_media_service.py`

这个脚本提供 3 个 HTTP 接口：

- `POST /api/generate-images`
- `POST /api/generate-tts`
- `POST /api/render-video`

作用分别是：

- 调用阿里云百炼文生图
- 调用阿里云百炼语音合成
- 用 `ffmpeg` 把单镜头图片和音频拼成最终视频

输出默认保存在当前目录下的 `media_output/`。

### 4. 成片样例

`urban_mystery_ep001.mp4`

这是一个已生成的示例成片，可直接作为本项目输出参考。它更适合告诉使用者“最终会得到什么”，比只看工作流结构更直观。

## 适用场景

这个版本更适合：

- 快速验证 AI 漫剧工作流能否跑通
- 做都市悬疑、冷色调、短视频节奏的内容样板
- 作为后续扩展的基础模板

如果你要做多角色、多世界观、多平台版本，建议在这个版本上继续拆知识库和节点提示词。

## 使用前准备

至少需要准备以下环境：

- 一个可用的 `Dify` 环境
- 已安装通义插件
- 可调用的通义模型权限
- 本机 `Python 3`
- 本机 `ffmpeg`
- 阿里云百炼 `DASHSCOPE_API_KEY`

## Dify 导入步骤

### 1. 导入工作流

在 Dify 中导入：

- `AI漫剧工作流-基础可导入版.yml`

### 2. 重新配置模型与插件

这个工作流里写死了通义插件依赖：

- `langgenius/tongyi:0.1.43`

如果你的 Dify 环境里插件版本不同，导入后需要检查以下节点是否正常：

- `generate_outline`
- `extract_outline`
- `generate_storyboard`
- `generate_image_prompt`
- `generate_scene_voice`
- `retrieve_knowledge`

### 3. 重新绑定知识库

工作流里的 `dataset_ids` 是导出时环境里的内部 ID，换环境后通常不能直接用。

你需要在 Dify 里重新创建或上传知识库，然后手动到 `retrieve_knowledge` 节点重新绑定。

推荐两种方式：

- 快速验证：把 4 个设定文件放进 1 个总知识库
- 长期维护：拆成 4 个独立知识库分别挂载

可参考 [知识库上传说明.md](./知识库上传说明.md)。

### 4. 检查 HTTP 节点地址

工作流默认把媒体服务地址写成：

- `http://host.docker.internal:8000/api/generate-images`
- `http://host.docker.internal:8000/api/generate-tts`
- `http://host.docker.internal:8000/api/render-video`

这通常适用于：

- Dify 跑在 Docker 容器内
- `aliyun_media_service.py` 跑在宿主机上

如果你的部署方式不同，需要改成你实际可访问的地址。

## 知识库上传建议

建议上传这 4 个文件：

- `角色库-林夏.md`
- `世界观库-都市悬疑.md`
- `画风规范库-日系漫画冷色都市.md`
- `平台规则库-抖音短剧.md`

建议优先级：

- 先跑通流程时：合并到 1 个知识库
- 准备长期维护时：拆成 4 个知识库

## 本地媒体服务启动方式

### 1. 安装依赖

这个脚本只使用 Python 标准库，不需要额外 `pip install`。

但你必须保证本机有：

- `ffmpeg`

可先执行：

```bash
ffmpeg -version
```

### 2. 配置环境变量

最少需要配置：

```bash
export DASHSCOPE_API_KEY="你的阿里云百炼Key"
```

可选环境变量如下：

```bash
export MEDIA_SERVICE_HOST="0.0.0.0"
export MEDIA_SERVICE_PORT="8000"
export MEDIA_OUTPUT_DIR="./media_output"

export DASHSCOPE_BASE_URL="https://dashscope.aliyuncs.com"

export ALIYUN_IMAGE_MODEL="wan2.7-image"
export ALIYUN_IMAGE_SIZE="1280*720"
export ALIYUN_IMAGE_WATERMARK="false"

export ALIYUN_TTS_MODEL="cosyvoice-v2"
export ALIYUN_TTS_VOICE="longxiaochun_v2"
export ALIYUN_TTS_FORMAT="wav"
export ALIYUN_TTS_SAMPLE_RATE="22050"
```

### 3. 启动服务

在当前目录执行：

```bash
python3 aliyun_media_service.py
```

默认监听：

```text
http://0.0.0.0:8000
```

### 4. 输出结果

每次工作流调用后，媒体文件会落到：

```text
media_output/<project_id>/
```

通常会包含：

- `images/`
- `audio/`
- `segments/`
- `<project_id>.mp4`

如果你只是想先看成片效果，不必先跑工作流，直接打开根目录中的 [urban_mystery_ep001.mp4](./urban_mystery_ep001.mp4) 即可。

## 工作流输入参数说明

开始节点 `start_project` 默认包含这些输入：

- `project_id` 项目 ID
- `title` 片名
- `genre` 题材
- `target_platform` 投放平台
- `target_duration_sec` 目标时长
- `episode_no` 集数
- `main_character` 主角
- `style_tag` 风格标签
- `need_narration` 是否需要旁白
- `audience_rating` 分级
- `story_seed` 剧情种子

当前默认样例偏向：

- 都市悬疑
- 抖音短剧
- 90 秒左右
- 女主深夜办公室异常事件

## 产出内容说明

工作流最终会生成一份结构化项目 JSON，里面包含：

- 项目基础信息
- 剧情大纲
- 清洗后的分镜
- 每个镜头的图像提示词
- 每个镜头的台词、旁白、语速、字幕
- 图片和音频生成后的本地路径
- 视频合成结果

这意味着它既能做成“只产出结构化脚本”，也能继续串联成“直接落地视频素材”。

## 常见问题

### 1. 导入后知识检索节点报错

大概率是 `dataset_ids` 已失效。重新上传知识库并手动绑定 `retrieve_knowledge` 节点。

### 2. HTTP 节点请求失败

优先检查：

- `aliyun_media_service.py` 是否已启动
- Dify 所在环境能否访问 `8000` 端口
- `host.docker.internal` 是否适用于你的部署方式

### 3. 图片能出，视频合成失败

通常是本机缺少 `ffmpeg`，或者 `ffmpeg` 不在 `PATH` 里。

### 4. 阿里云接口报错

优先检查：

- `DASHSCOPE_API_KEY` 是否正确
- 模型名是否仍可用
- 账号是否有对应模型权限

### 5. 角色一致性不稳定

先检查：

- 知识库是否正确挂载
- `generate_image_prompt` 节点提示词是否被改动
- `character_lock` 是否保持固定

## 建议的扩展方向

- 增加更多角色知识库，支持多角色剧情
- 按题材拆分世界观库，例如校园悬疑、赛博悬疑、职场惊悚
- 接入正式的视频渲染服务，而不是本地 `ffmpeg`
- 给图像、TTS、视频合成增加失败重试和任务状态回传
- 增加封面图、标题文案、发布文案输出节点

## 最短使用路径

如果你只是想先跑起来，按这个顺序做：

1. 在 Dify 导入 `AI漫剧工作流-基础可导入版.yml`
2. 上传 4 份知识库文件
3. 在 `retrieve_knowledge` 节点重新绑定知识库
4. 启动 `aliyun_media_service.py`
5. 配好 `DASHSCOPE_API_KEY`
6. 检查 3 个 HTTP 节点地址是否能访问
7. 运行工作流

## 备注

这个目录是“基础可导入版”，重点是先把主链路跑通，不是生产环境成品。真正用于稳定生产前，建议补充：

- 节点错误处理
- 超时重试
- 多项目隔离
- 任务状态记录
- 正式媒体服务部署方案
