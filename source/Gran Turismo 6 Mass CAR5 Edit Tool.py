import os
import struct
import shutil

def process_gt6_file_signature(filepath, out_filepath, y_mult, z_mult):
    try:
        with open(filepath, 'rb') as f:
            file_data = f.read()

        if not file_data.startswith(b'CAR5'):
            return False, "Not CAR5"

        
        main_offset_bytes = file_data[0x10:0x14]
        if not main_offset_bytes or len(main_offset_bytes) < 4:
            return False, "File too short"
        
        main_offset = struct.unpack('>I', main_offset_bytes)[0]
        if main_offset == 0 or main_offset >= len(file_data):
            return False, "Invalid main offset"

        
        cam_pointer_address = main_offset + 0x44

        # Error handling
        if cam_pointer_address + 4 > len(file_data):
             return False, "Header too short for cam offset"

        cam_offset_bytes = file_data[cam_pointer_address:cam_pointer_address+4]
        cam_offset = struct.unpack('>I', cam_offset_bytes)[0]
        
        if cam_offset == 0 or cam_offset >= len(file_data):
            return False, "Invalid camera offset pointer"
        
        
        chase_cam_base = cam_offset + 0x20
        y_address = chase_cam_base + 0x04
        z_address = chase_cam_base + 0x08
        
        if z_address + 4 > len(file_data):
            return False, "Camera addresses out of bounds"
        
        y_bytes = file_data[y_address:y_address+4]
        z_bytes = file_data[z_address:z_address+4]

        current_y = struct.unpack('>f', y_bytes)[0]
        current_z = struct.unpack('>f', z_bytes)[0]

        # If Y or Z are invalid values (e.g. +1000, or NaN), the offset is incorrect
        if current_y > 10.0 or current_y < -10.0 or current_z > 10.0 or current_z < -30.0:
            return False, f"Sanity check failed: Y={current_y:.2f}, Z={current_z:.2f} at offset {hex(cam_offset)}"

        
        new_y = current_y * y_mult
        new_z = current_z * z_mult

        
        os.makedirs(os.path.dirname(out_filepath), exist_ok=True)
        shutil.copy2(filepath, out_filepath)
        
        with open(out_filepath, 'r+b') as f_out:
            f_out.seek(y_address)
            f_out.write(struct.pack('>f', new_y))
            
            f_out.seek(z_address)
            f_out.write(struct.pack('>f', new_z))
            
        return True, "Success"
        
    except Exception as e:
        return False, str(e)

def scan_and_patch_gt6(input_dir, output_root, y_mult, z_mult):
    mod_root = os.path.join(output_root, "PDIPFS_UNPACKED_CAMERA_GT6")
    
    processed_count = 0
    skipped_not_info = 0
    skipped_not_car5 = 0
    skipped_errors = 0
    
    print(f"Scanning directory: {input_dir}")
    
    for root, _, files in os.walk(input_dir):
        for file in files:
            # GT6 Specific
            if file.lower() != "info":
                skipped_not_info += 1
                continue
                
            source_path = os.path.join(root, file)
            rel_path = os.path.relpath(source_path, input_dir)
            dest_path = os.path.join(mod_root, rel_path)
            
            success, reason = process_gt6_file_signature(source_path, dest_path, y_mult, z_mult)
            
            if success:
                processed_count += 1
            else:
                if reason == "Not CAR5":
                    skipped_not_car5 += 1
                else:
                    skipped_errors += 1
                    print(f"[!] Skipped {rel_path}: {reason}")

    print("\nOUTPUT")
    print(f"Files modified successfully: {processed_count}")
    print(f"Files failed (other errors): {skipped_errors}")
    if processed_count > 0:
        print(f"Output directory: {mod_root}")
        
if __name__ == "__main__":
    print("Gran Turismo 6 - CAR5 Edit Tool")
    print("------------------\n")

    # Get directory paths and clean quotes
    INPUT_DIRECTORY = input("Insert path to unpacked Gran Turismo 6 folder (must contain 'car' folder): ").strip().strip('"')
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
            
        
    print("\nStarting process...")
    scan_and_patch_gt6(INPUT_DIRECTORY, OUTPUT_DIRECTORY, Y_MULTIPLIER, Z_MULTIPLIER)
    
    # Prevent terminal closure on script completion
    input("\nPress Enter to exit...")
