import csv
from datetime import datetime, timedelta
import pm4py
import pandas as pd

def print_keys(data, indent=0):
    """
    Recursively prints keys from a dictionary (or dictionaries nested in lists).
    """
    if isinstance(data, dict):
        for key, value in data.items():
            # Print key with indentation
            print(' ' * indent + str(key))
            # Recursively call for nested dictionaries or lists
            print_keys(value, indent + 2)
    elif isinstance(data, list):
        for item in data:
            print_keys(item, indent)



def remove_key(data, key_to_remove):
    """
    Recursively remove all occurrences of key_to_remove from the data.
    """
    if isinstance(data, dict):
        # Remove the key if present in this dictionary
        if key_to_remove in data:
            del data[key_to_remove]
        # Recurse into the remaining keys
        for key in list(data.keys()):
            remove_key(data[key], key_to_remove)
    elif isinstance(data, list):
        # Iterate through list elements recursively
        for item in data:
            remove_key(item, key_to_remove)
            
            
# Extract lists from the JSON data
def data_grouping_conversion(data):
    operations = data['optimOperation']
    starts = data['start']
    ends = data['end']
    
    if operations == []:
        return
    
    if not isinstance(operations, list):
        operations = [operations]
    
    if not isinstance(starts, list):
        starts = [starts]
        
    if not isinstance(ends, list):
        ends = [ends]

    # List to store the grouped result
    grouped_ops = []

    # Initialize variables to track the current group
    current_op = None
    current_count = 0
    group_start = None

    # Iterate through the operations by index
    for i, op in enumerate(operations):
        if current_op is None:
            # Starting the first group
            current_op = op
            current_count = 1
            group_start = starts[i]
        elif op == current_op:
            # Increment count for the same operation
            current_count += 1
        else:
            # Group has ended; determine the group details using the previous group's last index
            group_end = ends[i - 1]
            group_name = f"OP{current_op}-{current_count}"
            grouped_ops.append({
                "activity": group_name,
                "start": group_start,
                "end": group_end
            })
            # Start a new group with the current operation
            current_op = op
            current_count = 1
            group_start = starts[i]

    # Process the last group (if any)
    if current_op is not None:
        group_end = ends[-1]
        group_name = f"OP{current_op}-{current_count}"
        grouped_ops.append({
            "activity": group_name,
            "start": group_start,
            "end": group_end
        })
    
    return grouped_ops

            
def save_to_csv(data, datetime_root, file_name):
    # Define the user-specified root time for time estimation.
    # (For example, the root is "2000-04-01 00:00:00")
    user_root = datetime_root
    root_dt = datetime.strptime(user_root, "%Y-%m-%d %H:%M:%S")
    formatted_start = root_dt.strftime('%Y%m%d%H%M%S')
    file_path=f"datasets/raw_csv/{file_name}.csv"

    # Open the CSV file for writing. The delimiter is set to semicolon.
    with open(file_path, 'w', newline='') as csvfile:
        writer = csv.writer(csvfile, delimiter=';')
        # Write the header row
        writer.writerow(['case_id', 'activity', 'timestamp'])
        
        # Iterate over each case in the data.
        for case_index, case in enumerate(data, start=1):
            # For each activity record in the case:
            if case is None:
                continue
            
            for record in case:
                # Compute the absolute timestamp from the start offset.
                # Here, 'start' is assumed to be in seconds.
                timestamp = root_dt + timedelta(seconds=record['start'])
                # Write the CSV row: case_id, activity, and formatted timestamp.
                writer.writerow([case_index, record['activity'], timestamp.strftime("%Y-%m-%d %H:%M:%S%z")])

    print(f"CSV file '{file_path}' has been created.")
    
    return file_path
    


def import_csv(file_path):
    raw_csv_data = pd.read_csv(file_path, sep=";")
    event_log = pm4py.format_dataframe(raw_csv_data, case_id='case_id', activity_key='activity', timestamp_key='timestamp', timest_format='%Y-%m-%d %H:%M:%S%z')

    event_log['time:timestamp'] = pd.to_datetime(event_log['time:timestamp'])
    
    start_activities = pm4py.get_start_activities(event_log)
    end_activities = pm4py.get_end_activities(event_log)
    print(f"Start activities: {start_activities}\nEnd activities: {end_activities}")
    return event_log



def csv_data_resort_cases(input_file, file_name):
    # Read the original CSV file using a semicolon as the delimiter.
    df = pd.read_csv(input_file, sep=';')

    # Convert the "timestamp" column to pandas datetime.
    df['timestamp'] = pd.to_datetime(df['timestamp'], format="%Y-%m-%d %H:%M:%S")

    # Container for the new sub-cases.
    sub_cases = []

    # Process each original case and split at every occurrence of "OP2-1".
    # When "OP2-1" is encountered, the accumulated events form a new case.
    for original_case in df['case_id'].unique():
        case_df = df[df['case_id'] == original_case].copy()
        case_df = case_df.sort_values('timestamp')  # Ensure events are in time order.
        current_chunk = []  # Container for events in the current sub-case.
        
        for idx, row in case_df.iterrows():
            current_chunk.append(row)
            if row['activity'] == 'OP2-1':
                # Once an event with "OP2-1" is found, store the current chunk as a sub-case.
                sub_cases.append(pd.DataFrame(current_chunk))
                current_chunk = []  # Reset for the next sub-case.
        # Optional: If events remain that do not end with OP2-1, decide how to handle them.
        if current_chunk:
            sub_cases.append(pd.DataFrame(current_chunk))

    # Now, reassign new case IDs and adjust the timestamps to form a continuous timeline.
    new_cases = []
    global_last_time = None  # This will hold the last timestamp of the previous sub-case.
    new_case_id = 1         # New case identifiers start at 1.

    for sub in sub_cases:
        sub = sub.sort_values('timestamp').reset_index(drop=True)
        # Compute the relative time differences within this sub-case.
        sub_min = sub.loc[0, 'timestamp']
        relative_times = sub['timestamp'] - sub_min  # Timedelta series for current sub-case.
        
        if global_last_time is None:
            # For the first sub-case, use its own start time as the base.
            new_base = sub_min
        else:
            # For subsequent sub-cases, start 1 second after the previous sub-case ended.
            new_base = global_last_time + pd.Timedelta(seconds=1)
        
        # Update timestamps: add the relative times to the new base.
        sub['timestamp'] = new_base + relative_times
        # Set the new case_id (this will overwrite the original case_id).
        sub['case_id'] = new_case_id
        new_case_id += 1
        
        # Update the global_last_time to the last timestamp in the current sub-case.
        global_last_time = sub['timestamp'].iloc[-1]
        
        new_cases.append(sub)

    # Concatenate all new cases into a single DataFrame.
    new_df = pd.concat(new_cases, ignore_index=True)

    # (Optional) Sort by case_id and timestamp if needed.
    new_df = new_df.sort_values(['case_id', 'timestamp'])

    # Select the final desired columns.
    new_df = new_df[['case_id', 'activity', 'timestamp']]

    # Write the modified DataFrame to a new semicolon-delimited CSV.
    new_df.to_csv(f'./datasets/processed/{file_name}.csv', sep=';', index=False)
    
    print(f"Modified CSV file './datasets/processed/{file_name}.csv' has been created.")
    
    return f'./datasets/processed/{file_name}.csv'


def parse_activity(activity):
    """
    Given an activity string in the format "OPx-y" (e.g., "OP4-3"), this function returns:
      - op_prefix: the part before the dash (e.g., "OP4")
      - count: the integer after the dash (e.g., 3)
    """
    op_prefix, count_str = activity.split('-')
    return op_prefix, int(count_str)


def csv_data_merge_operations(input_file, file_name):
    # =============================
    # Step 0. Read and preprocess CSV
    # =============================
    # Read the semicolon-separated CSV file and convert the timestamp column.
    df = pd.read_csv(input_file, sep=';')
    df['timestamp'] = pd.to_datetime(df['timestamp'], format="%Y-%m-%d %H:%M:%S")
    # Sort by timestamp to enforce the correct global order.
    df = df.sort_values('timestamp').reset_index(drop=True)

    # =============================
    # Step 1. Split into groups so that each group ends with "OP2-1"
    # =============================
    # We assume that an event with activity "OP2-1" marks the end of a case.
    groups = []     # List to store groups (cases)
    current_group = []  # Temporary container for the current case

    for _, row in df.iterrows():
        current_group.append(row)
        if row['activity'] == 'OP2-1':
            group_df = pd.DataFrame(current_group)
            groups.append(group_df)
            current_group = []  # start a new group

    # (Optional) If some leftover events exist that did not end with OP2-1,
    # you can either discard or treat them as a case. Here we add them.
    if current_group:
        groups.append(pd.DataFrame(current_group))

    # =============================
    # Step 2. Merge adjacent cases when the last event of one and
    # the first event of the next are "mergeable"
    # =============================
    # “Mergeable” means that the two events have the same OP prefix.
    merged_groups = []
    i = 0
    while i < len(groups):
        current = groups[i].reset_index(drop=True)
        if i < len(groups) - 1:
            next_group = groups[i+1].reset_index(drop=True)
            # Retrieve the last event of current group and the first event of the next group.
            op_last, count_last = parse_activity(current.loc[current.index[-1], 'activity'])
            op_first, count_first = parse_activity(next_group.loc[0, 'activity'])
            if op_last == op_first:
                # They can be merged.
                new_count = count_last + count_first
                new_activity = f"{op_last}-{new_count}"
                # Replace the last event of the current group with the merged result.
                current.loc[current.index[-1], 'activity'] = new_activity
                # Drop the first event from the next group since it’s merged.
                next_group = next_group.iloc[1:].reset_index(drop=True)
                # Concatenate the current group with the remaining events of the next group.
                current = pd.concat([current, next_group], ignore_index=True)
                # Skip the next group because it has been merged into the current one.
                i += 2
                merged_groups.append(current)
                continue
        # If no merging, simply add the current group.
        merged_groups.append(current)
        i += 1

    # =============================
    # Step 3. Adjust timestamps continuously and reassign case IDs
    # =============================
    # We want the timeline to be continuous across cases. For each case,
    # we reset its timestamps relative to a new base that is one second after
    # the previous case ended.
    adjusted_groups = []
    global_last_time = None
    new_case_id = 1

    for group in merged_groups:
        # Sort events in the group by timestamp.
        group = group.sort_values('timestamp').reset_index(drop=True)
        group_start = group.loc[0, 'timestamp']
        # Compute relative time differences for events in this group.
        rel_deltas = group['timestamp'] - group_start
        # Determine the new base timestamp:
        if global_last_time is None:
            new_base = group_start  # first group: no adjustment
        else:
            new_base = global_last_time + timedelta(seconds=1)
        # Update timestamps using the new base + relative differences.
        group['timestamp'] = new_base + rel_deltas
        # Assign a new case_id (all events in a merged group get the same ID).
        group['case_id'] = new_case_id
        new_case_id += 1
        # Update the global last time using the last event of this group.
        global_last_time = group['timestamp'].iloc[-1]
        adjusted_groups.append(group)

    # =============================
    # Step 4. Write out the modified CSV
    # =============================
    result_df = pd.concat(adjusted_groups, ignore_index=True)
    # Keep only the desired columns.
    result_df = result_df[['case_id', 'activity', 'timestamp']]
    # Write the DataFrame to a semicolon-delimited CSV file.
    result_df.to_csv(f'datasets/merged/{file_name}.csv', sep=';', index=False)

    print(f"Modified CSV file 'datasets/merged/{file_name}.csv' has been created.")
    
    return f'datasets/merged/{file_name}.csv'