# Gran Turismo CAR5 Editor Tool 

A simple tool written in Python to edit car `info` files in Gran Turismo 5 and Gran Turismo 6, allowing you to automate the tweaking of height and distance values of the chase camera for all cars.

##  Requirements

 You **must have** unpacked files for GT5 or GT6 stored somewhere in a folder for this to work.

##  Usage

1. Download and run the `.exe` file.
2. A command window will open. Follow the on-screen prompts to provide:
   * **Input Directory:** The path to your unpacked GT5/GT6 folder.
   * **Output Directory:** The path where you want to save the modified files.
   * **Height Multiplier (Y):** 
     * `> 1.0` lowers the camera.
     * `< 1.0` raises the camera.
   * **Distance Multiplier (Z):**
     * `< 1.0` brings the camera closer to the car.
     * `> 1.0` moves the camera further away.

3. The tool will process the files and generate a new folder with the exact same structure as the original, ready to be packed.


## Credits
Special thanks to Nenkai and Plunke/SockyNoob for the reverse engineering work on the `CAR5` structures and the creation of the binary template. 

## License

This tool is open-source and entirely free to use, share, and distribute. 
You are more than welcome to use it to create and publish your own mods. If you do, I would greatly appreciate it if you credited this tool by linking back to this repository in your mod's description or `README` file.