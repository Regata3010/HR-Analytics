#!/usr/bin/env python3
"""
Run topic annotation on recognition data with user-specified parameters.

Usage:
    python run_topic_annotation.py
"""

import argparse
import sys
import os
import json
import pandas as pd
import numpy as np
import boto3
import json5
from typing import Dict, Any, Optional, Tuple
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm


def calculate_cost(response: Dict[str, Any]) -> Tuple[int, int, float, float, float]:
    """
    Calculate the cost of a Claude API response.
    
    Args:
        response: The response from Claude
        
    Returns:
        Tuple of (input_tokens, output_tokens, input_cost, output_cost, total_cost)
    """
    # Constants for pricing
    INPUT_COST_PER_MILLION = 3
    OUTPUT_COST_PER_MILLION = 15
    
    # Extract token counts
    input_tokens = response['usage']['input_tokens']
    output_tokens = response['usage']['output_tokens']
    
    # Calculate costs
    input_cost = (input_tokens / 1_000_000) * INPUT_COST_PER_MILLION
    output_cost = (output_tokens / 1_000_000) * OUTPUT_COST_PER_MILLION
    
    total_cost = input_cost + output_cost
    
    return input_tokens, output_tokens, input_cost, output_cost, total_cost


def to_json(raw: str, verbose: bool = True) -> Optional[Dict[str, Any]]:
    """
    Convert raw string response to JSON, handling various formats.
    
    Args:
        raw: Raw string that might contain JSON
        verbose: Whether to print errors
        
    Returns:
        Parsed JSON as dict or None if parsing fails
    """
    if not raw:
        return None
    raw = raw.strip()
    map_not_found = lambda val, tgt: val if val >= 0 else tgt
    l_curly_idx = map_not_found(raw.find("{"), len(raw))
    r_curly_idx = map_not_found(raw.rfind("}"), 0) + 1
    l_square_idx = map_not_found(raw.find("["), len(raw))
    r_square_idx = map_not_found(raw.rfind("]"), 0) + 1

    start_idx = min(l_curly_idx, l_square_idx)
    end_idx = max(r_curly_idx, r_square_idx)

    if start_idx == len(raw) or end_idx == 1:
        return None
    try:
        return json5.loads(raw[start_idx:end_idx])
    except ValueError:
        return None


def get_claude_response(text: str, temperature: float = 0.1, max_tokens: int = 2000) -> Dict[str, Any]:
    """
    Get a response from Claude using AWS Bedrock.
    
    Args:
        text: The prompt text to send to Claude
        temperature: Controls randomness in generation
        max_tokens: Maximum tokens in the response
        
    Returns:
        The response from Claude
    """
    bedrock = boto3.client('bedrock-runtime')
    content_type = 'application/json'
    accept = 'application/json'
    
    messages = [
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": text
                }
            ]
        }
    ]

    body = json.dumps({
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": max_tokens,
        "messages": messages,
        'temperature': temperature
    })

    model_id = "anthropic.claude-3-7-sonnet-20250219-v1:0"
    
    # Try with the full ARN
    response = bedrock.invoke_model(
        modelId="arn:aws:bedrock:us-east-1:431002633201:inference-profile/us.anthropic.claude-3-7-sonnet-20250219-v1:0",
        contentType=content_type,
        accept=accept,
        body=body
    )
    return json.loads(response.get('body').read())


def get_content(response_body: Dict[str, Any]) -> str:
    """
    Extract the content from Claude's response.
    
    Args:
        response_body: The response body from Claude
        
    Returns:
        The text content
    """
    return response_body['content'][0]['text']


def format_award_info(row: pd.Series) -> str:
    """
    Format award information into a structured text format.
    
    Args:
        row: A pandas Series containing award data
        
    Returns:
        Formatted award information string
    """
    
    def format_single_value(value, label):
        """Helper function to format single values, skipping NaN"""
        if pd.isna(value):
            return ""
        return f"<{label}>\n{value}\n</>\n"
    
    # Build the formatted string
    result = ""
    
    # Recipient Information
    result += "<recipient_info>\n"
    
    # Name and job title
    result += format_single_value(row.get('rec_name'), 'name')
    result += format_single_value(row.get('rec_job_title'), 'job_title')
    
    # Business unit and department
    org_info = ""
    if 'rec_business_unit_name' in row and not pd.isna(row['rec_business_unit_name']):
        org_info += f"Business Unit: {row['rec_business_unit_name']}\n"
    if 'rec_department_name' in row and not pd.isna(row['rec_department_name']):
        org_info += f"Department: {row['rec_department_name']}\n"
    
    if org_info:
        result += org_info.rstrip() + "\n"
    
    result += "</>\n\n"
    
    # Nominator Information
    result += "<nominator_info>\n"
    
    # Name and job title
    result += format_single_value(row.get('nom_name'), 'name')
    result += format_single_value(row.get('nom_job_title'), 'job_title')
    
    # Business unit and department
    nom_org_info = ""
    if 'nom_business_unit_name' in row and not pd.isna(row['nom_business_unit_name']):
        nom_org_info += f"Business Unit: {row['nom_business_unit_name']}\n"
    if 'nom_department_name' in row and not pd.isna(row['nom_department_name']):
        nom_org_info += f"Department: {row['nom_department_name']}\n"
    
    if nom_org_info:
        result += nom_org_info.rstrip() + "\n"
    
    result += "</>\n\n"
    
    # Award Information
    result += "<award_info>\n"
    result += format_single_value(row.get('title'), 'award_title')
    result += format_single_value(row.get('message'), 'award_message')
    result += "</>\n"
    
    return result


def process_batch(batch_rows: pd.DataFrame, compressed_taxonomy: Dict[str, Any], temperature: float) -> Dict[str, Any]:
    """
    Process a batch of rows and get topic annotations from Claude.
    
    Args:
        batch_rows: DataFrame with batch data
        compressed_taxonomy: The taxonomy to use for classification
        temperature: Temperature for Claude response
        
    Returns:
        Dictionary with parsed results and original response
    """
    content = batch_rows['summary_dict_batch'].values
    
    template = '''
{
  "row1": [
    {"reason":"reasoning in max 10 tokens", "category_name": "name1","category_id":"A","sub_category_name":"name","sub_category_id": "A1"}
  ],
  "row2": [
    {"reason":"reasoning in max 10 tokens", "category_name": "name1","category_id":"A","sub_category_name":"name","sub_category_id": "A1"}
    {"reason":"reasoning in max 10 tokens", "category_name": "name1","category_id":"A","sub_category_name":"name","sub_category_id": "A1"}
    ...
  ]
  ...
}
'''
    
    prompt = f'''
Role: You are a HR researcher.
<recognition data>
{content}
</>
<taxonomy>
{compressed_taxonomy}
</>
<Task>
Add the most relevant tag to each row. 
Focus on identifying the single strongest tag that best represents the content. 
Follow this format:
{template}
</>
'''
    
    res = get_claude_response(prompt, temperature=temperature)
    content = get_content(res)
    content_json = to_json(content)
    
    return {"parsed_content": content_json, "original_response": res}


def extract_and_map_tags(result_dataframe: pd.DataFrame, taxonomy_data: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
    """
    Extract category and subcategory information from the dataframe's tagged_results column
    and map to taxonomy if provided.
    
    Parameters:
    - result_dataframe: DataFrame with a tagged_results column containing nested data
    - taxonomy_data: Dictionary containing taxonomy information (optional)
    
    Returns:
    - DataFrame with batch_id, row_id, category_id, category_name, subcategory_id, and subcategory_name columns
    """
    # Create a list to store all extracted data
    all_data = []
    
    # Process each row in the result dataframe
    for idx, row in result_dataframe.iterrows():
        # Get batch_id if it exists
        batch_id = row.get('batch_id', idx)
        
        # Get the tagged_results dictionary
        tagged_results = row['tagged_results']
        
        # Process each row in the tagged_results
        for row_key, items in tagged_results.items():
            # Skip if not a valid row key
            if not isinstance(row_key, str) or not row_key.startswith('row'):
                continue
                
            # Process each item in the row
            for item in items:
                # Extract category and subcategory information
                reason = item.get('reason', '')
                category_id = item.get('category_id', '')
                category_name = item.get('category_name', '')
                subcategory_id = item.get('sub_category_id', '')
                subcategory_name = item.get('sub_category_name', '')
                
                # Add taxonomy mapping if available
                taxonomy_info = {}
                if taxonomy_data and 'recognition_taxonomy' in taxonomy_data:
                    if category_name in taxonomy_data['recognition_taxonomy']:
                        category_info = taxonomy_data['recognition_taxonomy'][category_name]
                        taxonomy_info['category_description'] = category_info.get('description', '')
                
                # Add to results
                data_row = {
                    'batch_id': batch_id,
                    'row_id': row_key,
                    'reason': reason,
                    'category_id': category_id,
                    'category_name': category_name,
                    'subcategory_id': subcategory_id,
                    'subcategory_name': subcategory_name
                }
                
                # Add taxonomy data if available
                data_row.update(taxonomy_info)
                        
                all_data.append(data_row)
    
    # Create DataFrame from all data
    result_df = pd.DataFrame(all_data)
    
    # Sort by batch_id and natural sorting of row_id if row_id column exists
    if 'row_id' in result_df.columns and not result_df.empty:
        result_df['sort_key'] = result_df['row_id'].str.extract(r'row(\d+)').astype(int)
        result_df = result_df.sort_values(['batch_id', 'sort_key'])
        result_df = result_df.drop('sort_key', axis=1)
    
    return result_df


def get_input_with_default(prompt: str, default: str, validation_fn=None) -> str:
    """
    Get user input with a default value and optional validation.
    
    Args:
        prompt: The prompt to show the user
        default: The default value
        validation_fn: Optional validation function
        
    Returns:
        The user input or default value
    """
    while True:
        user_input = input(f"{prompt} [{default}]: ").strip() or default
        if validation_fn is None or validation_fn(user_input):
            return user_input
        print("Invalid input. Please try again.")


def main():
    """Main function to run topic annotation."""
    print("Topic Annotation Configuration")
    print("=" * 50)
    print("\nNote: Please ensure all data files are in the 'data/' directory")
    print()
    
    # Get input file
    input_file = get_input_with_default(
        "Award CSV filename",
        "award_GE.csv",
        lambda x: os.path.exists(f"data/{x}")
    )
    input_file = f"data/{input_file}"
    
    # Get sample size
    sample_size = int(get_input_with_default(
        "Sample size (number of records, max 10000)",
        "1000",
        lambda x: x.isdigit() and 0 < int(x) <= 10000
    ))
    
    # Get temperature
    temperature = float(get_input_with_default(
        "Temperature (0.0-1.0)",
        "0.1",
        lambda x: x.replace('.', '').isdigit() and 0 <= float(x) <= 1
    ))
    
    # Get number of workers
    workers = int(get_input_with_default(
        "Number of concurrent workers",
        "4",
        lambda x: x.isdigit() and 1 <= int(x) <= 10
    ))
    
    # Get output file
    output_file = get_input_with_default(
        "Output CSV filename",
        "annotated_results.csv"
    )
    # Ensure output directory exists
    if not os.path.exists("output"):
        os.makedirs("output")
    output_file = f"output/{output_file}"
    
    # Load taxonomy
    taxonomy_file = get_input_with_default(
        "Taxonomy JSON filename",
        "compressed_taxonomy_with_ids_GE.json",
        lambda x: os.path.exists(f"data/{x}")
    )
    taxonomy_file = f"data/{taxonomy_file}"
    
    print("\nConfiguration Summary:")
    print(f"  Input file: {input_file}")
    print(f"  Sample size: {sample_size}")
    print(f"  Temperature: {temperature}")
    print(f"  Workers: {workers}")
    print(f"  Output file: {output_file}")
    print(f"  Taxonomy file: {taxonomy_file}")
    
    confirm = input("\nProceed with these values? [Y/n]: ").strip().lower()
    if confirm == 'n':
        print("Configuration cancelled.")
        sys.exit(0)
    
    # Output directory already created above
    
    print("\nLoading data...")
    
    # Load taxonomy
    with open(taxonomy_file, 'r') as f:
        compressed_taxonomy = json.load(f)
    
    # Load and prepare data
    df_award = pd.read_csv(input_file)
    
    # Check if we need to join with other data
    if 'rec_name' not in df_award.columns:
        print("Joining with people and function data...")
        
        # Load additional data
        people_file = get_input_with_default(
            "People CSV filename",
            "people_GE.csv",
            lambda x: os.path.exists(f"data/{x}")
        )
        people_file = f"data/{people_file}"
        
        function_file = get_input_with_default(
            "Function CSV filename", 
            "function_GE.csv",
            lambda x: os.path.exists(f"data/{x}")
        )
        function_file = f"data/{function_file}"
        
        df_people = pd.read_csv(people_file)
        df_function = pd.read_csv(function_file)
        
        # Join metadata
        df_meta = pd.merge(df_people, df_function, left_on='id', right_on='PK_PERSON', how='inner')
        df_meta['is_active'] = df_meta['Expire'].isnull()
        df_meta['name'] = df_meta['firstname'] + ' ' + df_meta['lastname']
        
        # Create copies for recognizers and nominees
        col_interest = ['PK_PERSON', 'name', 'job_title', 'business_unit_name', 'department_name', 'is_active']
        df_meta_interest = df_meta[col_interest]
        
        df_rec = df_meta_interest.copy()
        df_rec = df_rec.rename(columns={
            'PK_PERSON': 'rec_id',
            'name': 'rec_name',
            'job_title': 'rec_job_title',
            'business_unit_name': 'rec_business_unit_name',
            'department_name': 'rec_department_name',
            'is_active': 'rec_is_active'
        })
        
        df_nom = df_meta_interest.copy()
        df_nom = df_nom.rename(columns={
            'PK_PERSON': 'nom_id',
            'name': 'nom_name',
            'job_title': 'nom_job_title',
            'business_unit_name': 'nom_business_unit_name',
            'department_name': 'nom_department_name',
            'is_active': 'nom_is_active'
        })
        
        # Join data
        df_merged = pd.merge(df_award, df_rec, on='rec_id', how='left')
        df_final = pd.merge(df_merged, df_nom, on='nom_id', how='left')
        df_final = df_final.drop_duplicates('message')
    else:
        df_final = df_award
    
    # Sample data
    print(f"\nSampling {sample_size} records...")
    df = df_final.sample(n=min(sample_size, len(df_final)), random_state=42)
    
    # Format data
    print("Formatting data...")
    df['formatted_info'] = df.apply(format_award_info, axis=1)
    
    # Reset index and create batch information
    df = df.reset_index(drop=True)
    df['batch_id'] = np.ceil((np.arange(len(df)) + 1) / 20).astype(int)
    df['row_in_batch'] = 'row' + ((np.arange(len(df)) % 20) + 1).astype(str)
    df['summary_dict_batch'] = df['row_in_batch'] + ': ' + df['formatted_info'].astype(str)
    
    # Process batches
    unique_batches = df['batch_id'].unique()
    num_batches = len(unique_batches)
    print(f"\nProcessing {num_batches} batches with {workers} workers...")
    
    results = []
    total_cost = 0
    failed_batches = []
    
    def process_single_batch(batch_id):
        """Process a single batch and return results."""
        try:
            batch_rows = df[df['batch_id'] == batch_id].copy()
            result = process_batch(batch_rows, compressed_taxonomy, temperature)
            
            if result['parsed_content']:
                # Calculate cost
                _, _, _, _, batch_cost = calculate_cost(result['original_response'])
                
                return {
                    'batch_id': batch_id,
                    'tagged_results': result['parsed_content'],
                    'original_response': result['original_response'],
                    'cost': batch_cost,
                    'success': True
                }
            else:
                return {
                    'batch_id': batch_id,
                    'success': False,
                    'error': 'Failed to parse response'
                }
        except Exception as e:
            return {
                'batch_id': batch_id,
                'success': False,
                'error': str(e)
            }
    
    # Process batches concurrently
    with ThreadPoolExecutor(max_workers=workers) as executor:
        # Submit all tasks
        future_to_batch = {executor.submit(process_single_batch, batch_id): batch_id 
                          for batch_id in unique_batches}
        
        # Process completed tasks with progress bar
        with tqdm(total=num_batches, desc="Processing batches") as pbar:
            for future in as_completed(future_to_batch):
                batch_id = future_to_batch[future]
                try:
                    result = future.result()
                    
                    if result['success']:
                        results.append({
                            'batch_id': result['batch_id'],
                            'tagged_results': result['tagged_results'],
                            'original_response': result['original_response']
                        })
                        total_cost += result['cost']
                    else:
                        failed_batches.append((batch_id, result.get('error', 'Unknown error')))
                        
                except Exception as e:
                    failed_batches.append((batch_id, str(e)))
                
                pbar.update(1)
    
    print(f"\n\nProcessing complete!")
    print(f"Successfully processed: {len(results)}/{num_batches} batches")
    if failed_batches:
        print(f"Failed batches: {len(failed_batches)}")
        for batch_id, error in failed_batches[:5]:  # Show first 5 errors
            print(f"  - Batch {batch_id}: {error}")
        if len(failed_batches) > 5:
            print(f"  ... and {len(failed_batches) - 5} more")
    print(f"Total cost: ${total_cost:.4f}")
    
    # Create result dataframe
    result_df = pd.DataFrame(results)
    
    # Extract and map tags
    print("\nExtracting tags...")
    exploded_df = extract_and_map_tags(result_df, compressed_taxonomy)
    
    # Merge with original data
    df_result = pd.merge(df, exploded_df, 
                        left_on=['batch_id', 'row_in_batch'], 
                        right_on=['batch_id', 'row_id'], 
                        how='inner')
    
    # Save results
    print(f"\nSaving results to {output_file}...")
    df_result.to_csv(output_file, index=False)
    
    print(f"\nSuccess! Annotated {len(df_result)} records.")
    print(f"Results saved to: {output_file}")
    
    # Show sample results
    show_sample = input("\nShow sample results? [y/N]: ").strip().lower()
    if show_sample == 'y':
        sample = df_result.sample(n=min(5, len(df_result)))
        for _, row in sample.iterrows():
            print(f"\n{'='*50}")
            print(f"Award ID: {row.get('award_id', 'N/A')}")
            print(f"Message: {row.get('message', 'N/A')[:100]}...")
            print(f"Category: {row['category_name']}")
            print(f"Subcategory: {row['subcategory_name']}")
            print(f"Reason: {row['reason']}")


if __name__ == '__main__':
    main()