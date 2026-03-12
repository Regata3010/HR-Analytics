# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a **Topic Taxonomy Pipeline** for automated topic taxonomy generation and annotation of employee recognition data. It uses AWS Bedrock (Claude 3.7 Sonnet) for NLP processing and R for visualization.

## Setup & Environment

```bash
# Create and activate conda environment
conda env create -f environment.yml
conda activate work-behavior-taxonomy

# AWS credentials must be configured for Bedrock access
aws configure
```

**Python 3.9+** with dependencies: pandas, numpy, boto3, tqdm, json5, pyperclip
**R 4.0+** with libraries: readr, dplyr, ggplot2, treemapify, scales, stringr, tidyr

## Running the Pipeline

The pipeline has 3 executable stages (Stage 1 is manual SQL extraction). All scripts use interactive CLI prompts with sensible defaults.

```bash
# Stage 2: Create taxonomy from award data
python create_taxonomy.py

# Stage 3: Annotate awards using the generated taxonomy
python run_topic_annotation.py

# Stage 4: Generate visualizations (run in R/RStudio)
source('simple_visual.R')
```

There are no automated tests or CI/CD in this project.

## Architecture

### 3-Stage Pipeline

**`create_taxonomy.py`** (Stage 2) — Iterative taxonomy creation:
- Loads CSV award data, samples and deduplicates by message
- Processes in fixed 20-record batches sent to Claude
- Batch 1 creates an initial taxonomy; subsequent batches identify additions and merge
- Every N batches, a compression step deduplicates/merges similar categories via Claude
- Outputs `compressed_taxonomy_with_ids.json` with hierarchical IDs (A, A1, A2, B, B1...)
- Supports resuming from any batch number via checkpoint/pickle files

**`run_topic_annotation.py`** (Stage 3) — Concurrent classification:
- Loads taxonomy JSON + award CSV data
- Sends 20-record batches to Claude with the full taxonomy for classification
- Uses `ThreadPoolExecutor` with configurable workers (1-10) for concurrent processing
- Each award gets: category_id, category_name, subcategory_id, subcategory_name, reasoning
- Outputs merged CSV with annotations

**`simple_visual.R`** (Stage 4) — Visualization:
- Generates donut charts (category distribution), treemaps (subcategory breakdown), and stacked bar charts (categories by award type)
- Configurable data files, output directory, and filtering

### Key Patterns

- **AWS Bedrock model**: `us.anthropic.claude-3-7-sonnet-20250219-v1:0` via `arn:aws:bedrock:us-east-1:431002633201:inference-profile/...`
- **Cost tracking**: Input $3/M tokens, Output $15/M tokens — accumulated and displayed per run
- **Batch size**: Always 20 records, formatted as numbered rows (row1–row20)
- **Error recovery**: Pickle serialization of Claude responses; checkpoint files saved before failures
- **JSON parsing**: Uses `json5` as fallback for malformed Claude JSON responses
- **Prompt design**: Role-based prompts using grounded theory methodology, focused on "areas of impact"

### Taxonomy JSON Structure

```json
{
  "recognition_taxonomy": {
    "Category Name": {
      "id": "A",
      "description": "...",
      "subcategories": [
        { "id": "A1", "name": "Subcategory 1" }
      ]
    }
  }
}
```

### Input Data Schema

CSV with columns: `award_id`, `title`, `message`, `award_reason`, `award_date`, `value`, `rec_id`, `rec_name`, `rec_job_title`, `rec_department_name`, `rec_business_unit_name`, `nom_id`, `nom_name`, `nom_job_title`, `nom_department_name`, `nom_business_unit_name`
