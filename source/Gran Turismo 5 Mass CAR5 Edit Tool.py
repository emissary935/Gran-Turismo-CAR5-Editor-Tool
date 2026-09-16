import os
import sys
import struct
import shutil
import csv

# I have to do this to include the necessary car data into the exe without cluttering the code here
def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


CAR_NAMES_MAP = {}
REVERSE_NAMES_MAP = {}
CAR_HEIGHTS = {}
CAR_LENGTHS = {}

def load_csv_data():
    try:
        with open(resource_path('MODEL_INFO.csv'), 'r', encoding='utf-8-sig') as f:
            for line in f:
                parts = line.strip().split(',')
                if len(parts) >= 3 and parts[1] != 'Label':
                    CAR_NAMES_MAP[parts[1]] = parts[2]
    except Exception:
        pass

    official_names_map = {}
    try:
        with open(resource_path('CAR_NAME.csv'), mode='r', encoding='utf-8-sig') as f:
            next(f)
            for line in f:
                parts_left = line.strip().split(',', 2)
                if len(parts_left) == 3:
                    internal_label = parts_left[1]
                    official_name = parts_left[2].rsplit(',', 2)[0].replace('"', '')
                    official_names_map[internal_label] = official_name
    except Exception:
        pass

    for internal, official in official_names_map.items():
        REVERSE_NAMES_MAP[official] = internal

    try:
        with open(resource_path('CHASSIS.csv'), mode='r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                label = row.get('Label', '')
                if label.startswith('ch_') and label.endswith('_a'):
                    car_name = label[3:-2]
                    try:
                        CAR_HEIGHTS[car_name] = float(row.get('height', '0'))
                        CAR_LENGTHS[car_name] = float(row.get('length', '0'))
                    except ValueError:
                        pass
    except Exception:
        pass

def process_gt5_file_signature(filepath, out_filepath, filename, y_mult, z_mult, target_fov, target_yaw, use_smart_pos):
    try:
        with open(filepath, 'rb') as f:
            file_data = f.read()

        if not file_data.startswith(b'CAR5'):
            return False, "Not CAR5"

        main_offset_bytes = file_data[0x10:0x14]
        if not main_offset_bytes:
            return False, "File too short"
        
        main_offset = struct.unpack('>I', main_offset_bytes)[0]
        if main_offset == 0 or main_offset >= len(file_data):
            return False, "Invalid main offset"

        # Error handling
        cam_pointer_address = main_offset + 0x44
        if cam_pointer_address + 4 > len(file_data):
             return False, "Header too short for cam offset"

        cam_offset_bytes = file_data[cam_pointer_address:cam_pointer_address+4]
        cam_offset = struct.unpack('>I', cam_offset_bytes)[0]
        
        chase_cam_base = cam_offset + 0x20
        y_address = chase_cam_base + 0x04
        z_address = chase_cam_base + 0x08
        yaw_address = chase_cam_base + 0x0C
        fov_address = chase_cam_base + 0x18
        
        y_bytes = file_data[y_address:y_address+4]
        z_bytes = file_data[z_address:z_address+4]
        yaw_bytes = file_data[yaw_address:yaw_address+4]
        fov_bytes = file_data[fov_address:fov_address+4]
        
        if len(y_bytes) < 4 or len(z_bytes) < 4 or len(yaw_bytes) < 4 or len(fov_bytes) < 4:
            return False, "Incomplete float data"

        current_y = struct.unpack('>f', y_bytes)[0]
        current_z = struct.unpack('>f', z_bytes)[0]
        current_yaw = struct.unpack('>f', yaw_bytes)[0]
        current_fov = struct.unpack('>f', fov_bytes)[0]

        # If Y or Z are invalid values (e.g. +1000, or NaN), the offset is incorrect
        if current_y > 10.0 or current_y < -10.0 or current_z > 10.0 or current_z < -30.0:
            return False, f"Sanity check failed: Y={current_y:.2f}, Z={current_z:.2f}. Offset {hex(cam_offset)} is wrong."

        
        new_y = current_y * y_mult
        new_z = current_z * z_mult
        new_yaw = target_yaw if target_yaw is not None else current_yaw
        new_fov = target_fov if target_fov is not None else current_fov

        
        if use_smart_pos:
            internal_label = CAR_NAMES_MAP.get(filename, filename)
            internal_label = REVERSE_NAMES_MAP.get(internal_label, internal_label)
            
            car_height_mm = CAR_HEIGHTS.get(internal_label, 1300.0)
            car_length_mm = CAR_LENGTHS.get(internal_label, 4300.0)
            
            if car_height_mm > 1300.0:
                extra_h = (car_height_mm - 1300.0) / 1000.0
                new_y -= (extra_h * 0.75) + ((extra_h * 2.0) * 0.15)
                new_yaw += (extra_h * 2.0)
                
            if car_length_mm > 4300.0:
                extra_l = (car_length_mm - 4300.0) / 1000.0
                new_z -= extra_l 

        #  Hardcaps to hopefully not have any issues
        new_yaw = max(0.0, min(20.0, new_yaw))
        new_fov = max(1.0, min(5.0, new_fov))

        os.makedirs(os.path.dirname(out_filepath), exist_ok=True)
        shutil.copy2(filepath, out_filepath)
        
        with open(out_filepath, 'r+b') as f_out:
            f_out.seek(y_address)
            f_out.write(struct.pack('>f', new_y))
            f_out.seek(z_address)
            f_out.write(struct.pack('>f', new_z))
            f_out.seek(yaw_address)
            f_out.write(struct.pack('>f', new_yaw))
            f_out.seek(fov_address)
            f_out.write(struct.pack('>f', new_fov))
            
        return True, "Success"
        
    except Exception as e:
        return False, str(e)

def scan_and_patch_gt5(input_dir, output_root, y_mult, z_mult, target_fov, target_yaw, use_smart_pos):
    mod_root = os.path.join(output_root, "PDIPFS_UNPACKED_CAMERA_GT5")
    
    processed_count = 0
    skipped_has_ext = 0
    skipped_not_car5 = 0
    skipped_errors = 0
    
    print(f"Scanning directory: {input_dir}")
    
    for root, _, files in os.walk(input_dir):
        for file in files:
            if "." in file:
                skipped_has_ext += 1
                continue
                
            source_path = os.path.join(root, file)
            rel_path = os.path.relpath(source_path, input_dir)
            dest_path = os.path.join(mod_root, rel_path)
            
            success, reason = process_gt5_file_signature(
                source_path, dest_path, file, 
                y_mult, z_mult, target_fov, target_yaw, use_smart_pos
            )
            
            if success:
                processed_count += 1
            else:
                if reason == "Not CAR5":
                    skipped_not_car5 += 1
                else:
                    skipped_errors += 1
                    print(f"[!] Skipped {file}: {reason}")

    print("\nOUTPUT")
    print(f"Files modified successfully: {processed_count}")
    print(f"Files failed (other errors): {skipped_errors}")
    if processed_count > 0:
        print(f"Output directory: {mod_root}")

if __name__ == "__main__":
    print("Gran Turismo 5 - CAR5 Mass Edit Tool")
    print("------------------------------------\n")

    
    load_csv_data()
    # Get directory paths and clean quotes
    INPUT_DIRECTORY = input("Insert path to unpacked Gran Turismo 5 car folder: ").strip().strip('"')
    OUTPUT_DIRECTORY = input("Insert output path where the edited files will be saved: ").strip().strip('"')
    
    # Get Y multiplier and validate float
    while True:
        try:
            Y_MULTIPLIER = float(input("Insert Height Multiplier (e.g., 0.95) > 1.0 lowers the camera, < 1.0 raises it: ").strip())
            break
        except ValueError:
            print("Invalid input. Please enter a valid number.")
            
    # Get Z multiplier and validate float        
    while True:
        try:
            Z_MULTIPLIER = float(input("Insert Distance Multiplier (e.g., 0.90) < 1.0 brings it closer, > 1.0 moves it further away: ").strip())
            break
        except ValueError:
            print("Invalid input. Please enter a valid number.")
    
    print("\n* NOTE: Yaw and FOV edits require a specific RPCS3 patch to take effect in-game.")
    
    raw_fov_input = input("Insert target FOV value (1.0 to 3.0, default is 2.699007) or press Enter to skip: ").strip()
    TARGET_FOV = float(raw_fov_input) if raw_fov_input else None

    raw_yaw_input = input("Insert target Yaw value (0.0 to 20.0, default is 8.0) or press Enter to skip: ").strip()
    TARGET_YAW = float(raw_yaw_input) if raw_yaw_input else None

    smart_input = input("\nEnable dynamic camera adjustment for large vehicles? (Y/N, default is Y): ").strip().lower()
    USE_SMART_POS = smart_input != 'n'
        
    print("\nStarting process...")
    scan_and_patch_gt5(INPUT_DIRECTORY, OUTPUT_DIRECTORY, Y_MULTIPLIER, Z_MULTIPLIER, TARGET_FOV, TARGET_YAW, USE_SMART_POS)
    
    # Prevent terminal closure on script completion
    input("\nPress Enter to exit...")
