# 背包道具图标验收 CLI

一个 Python 命令行示例，把**确定性图片规则**与**图片 VLM 内容判断**串成一条验收流程。当前默认验收要求是「一把剑，且图中不含文字」。

## 判定流程

1. Pillow 解码图片；记录实际格式和宽高。
2. 检查实际格式为 PNG、尺寸为 `256×256`、至少有一个完全透明像素（alpha=0），并且至少有一个可见像素（alpha>0）。
3. 任何规则失败都直接判为「不通过」，并跳过 VLM，避免把坏文件交给模型。
4. 规则全部通过后，把图片和 `--require` 内容要求发给一个 OpenAI Chat Completions 兼容的视觉模型。模型只能给出「通过」「不通过」「人工复核」及简体中文理由。模型调用失败、回复格式异常也转为「人工复核」，绝不默认放行。

规则能查格式、尺寸和透明度，不能判断图里画的是剑还是斧头；VLM 能看语义但可能误判，所以两类结果分开记录。

## 安装

需要 Python 3.10+。项目只依赖 Pillow；HTTP 调用使用 Python 标准库。

```powershell
cd D:\study\backpack-icon-qa
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

也可以不安装，在项目目录运行 `python -m iconqa ...`。

## 第 1 天：规则验收

附带的样例含正常图、尺寸错误图、不透明图和损坏图。命令会输出逐条规则及具体原因：

```powershell
python -m iconqa validate data/synthetic30/images/sword_ok_01.png --rules-only
python -m iconqa validate data/synthetic30/images/wrong_size_01.png --rules-only
python -m iconqa validate data/synthetic30/images/opaque_background_01.png --rules-only
```

`--rules-only` 下，规则通过只表示文件层验收成功；完整内容尚未验收，因此最终状态是「人工复核」。规则失败会直接是「不通过」。程序以 0 表示最终通过，1 表示不通过或人工复核，2 表示命令或配置错误。

## 第 2 天：接入图片 VLM

默认适配 OpenAI Chat Completions 风格的 `image_url` 输入。长期配置放在项目根目录的 `config.local.json`，不需要每开一个 PowerShell 窗口就重新设置：

```powershell
if (-not (Test-Path config.local.json)) { Copy-Item config.local.json.example config.local.json }
notepad config.local.json
```

把文件内容改成中转站提供的参数：

```json
{
  "api_key": "中转站密钥",
  "base_url": "https://你的中转站API根地址/v1",
  "model": "中转站提供的视觉模型名"
}
```

`config.local.json` 已加入 `.gitignore`，不会被 Git 跟踪。不要把真实密钥写进 `config.local.json.example` 或提交到仓库。环境变量 `OPENAI_API_KEY`、`ICONQA_VLM_BASE_URL` 和 `ICONQA_VLM_MODEL` 仍可临时覆盖本地配置。配置好后运行：

```powershell
python -m iconqa validate data/synthetic30/images/sword_ok_01.png --require "一把剑，且不含文字"
```

检查结果含规则明细、模型状态、理由、模型名和调用耗时。规则不通过时不会上传图像。规则通过后图像会发送到配置的模型服务；使用真实素材前，应按组织的数据处理要求选择服务和素材。

## 第 3–5 天：人工标注与对比

`data/synthetic30/manifest.csv` 包含 30 张本地合成图片，每张记录 `image` 路径、标签、来源、标签生成方式和理由。标签为 `accept`、`reject`、`review`。样例来源记录说明它们由本仓库脚本用 Pillow 图形原语生成；标签是根据合成时指定的图形类别编写的，不是独立标注员盲标。因此它适合先打通工具和检查统计口径，不足以测出真实素材上的模型误判率，也不能代表生产准确率。

标注约定：`accept` 表示满足内容要求；`reject` 表示明确违反要求；`review` 表示人也无法从图像中可靠判定。每张图的最终验收要求在同一批 benchmark 中固定，避免边看模型输出边改标签。

没有 API 密钥时可以先产出规则基线：

```powershell
python -m iconqa benchmark `
  --manifest data/synthetic30/manifest.csv `
  --rules-only `
  --output reports/rules-baseline.json `
  --csv reports/rules-baseline.csv
```

规则基线会揭示仅靠格式/尺寸/透明度检查会放过多少内容错误。配置模型后，省略 `--rules-only` 再运行同一 manifest，便会额外产生模型混淆矩阵、人工复核数和耗时对比。用于正式评估时，应将约 30 张真实图标由人独立标注并复核分歧，然后把真实来源和标签写入同样的 CSV；保留 `annotation_method` 字段说明标注方式。

运行对比需要设置 VLM 密钥：

```powershell
python -m iconqa benchmark `
  --manifest data/synthetic30/manifest.csv `
  --require "一把剑，且不含文字" `
  --output reports/benchmark.json `
  --csv reports/benchmark.csv
```

JSON 报告保留每张图的标签、规则命中、VLM 理由、耗时和总指标；CSV 便于表格查看。指标包括：

- 仅规则与规则 + VLM 各自的真实标签 × 预测标签混淆矩阵；
- 被错误放行的 reject 数、被错误拦截的 accept 数；
- VLM 调用数、人工复核数量和比例；
- 两条流程的平均耗时、增加的平均耗时、VLM P50/P95 延迟；
- 按默认每张 45 秒折算的人工复核分钟数。这个工时是可通过 `--review-seconds` 调整的估算，不是实测人工耗时。

每次 benchmark 会对规则通过的图片逐张调用模型，规则失败的图片直接拒绝并跳过模型。`review` 标签按三分类精确匹配；仅规则基线没有人工复核状态，因此它在 review 样例上的三分类匹配不会算正确。请先逐张核对 manifest 标签，再解读混淆矩阵；30 张小样本只能用于发现错误类型和比较流程，不能宣称模型质量已达到上线标准。

## 调整数据与要求

编辑 manifest 或为真实素材创建同样字段的 CSV。相对图片路径按 manifest 所在目录解析。建议人工标签前先固定验收要求、记录素材来源、独立标注，再复核有分歧的行。内容要求通过 `--require` 输入，不参与 Pillow 规则判断。

重新生成可复现的合成样例：

```powershell
python scripts/create_samples.py
```
