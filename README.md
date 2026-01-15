# QPrimaryFlightDisplay v2

A Primary Flight Display (PFD) built with PyQt (PySide6), featuring a stylistic blend of Airbus, Boeing, and Garmin aesthetics.

## Features

- **Standalone & Networked:** Runs as an independent executable and receives communication via UDP+JSON. (The PFD acts as a data sink and does not broadcast outbound information).
- **Smooth Animations:** Features silky-smooth transitions during data updates.
- **Debug Friendly:** Supports direct parameter injection via the command line for instant visualization and development debugging.
- **Hardware Acceleration:** Supports OpenGL rendering to enhance performance.
- **Unified Interface:** Provides a single display interface integrating standard flight instruments.
- **Scalable UI:** Supports arbitrary aspect ratios and UI scaling.
- **Easy Integration:** Simple to use and easy to embed (see examples).
- **Custom Widgets:** Built using drawing primitives, requiring only the core Qt framework without heavy external dependencies.
- **Flexible Deployment:** Can function as a standalone application or as a widget within a larger software system.

![1](screenshots/1.png)
![1](screenshots/2.png)

Compared to the initial version, this v2 release supports nearly 50 data display or control commands:

### Checklist: Real-time Controllable Commands

The following list defines the controllable commands and their initial values.
*> **Note:** The decimal points in the floating-point numbers below must not be omitted. Python relies on them to determine variable types during initialization; omitting them will cause issues with subsequent automatic type handling.*

```python
# !!! Do not omit the decimal point during initialization, or Python type inference will fail !!!
ais_mask_on=1,        # AIS Mask. Set to 0 for a Garmin-like style.

###### AIS (Attitude & Air Data)
roll=0.0,             # Roll attitude. Positive value = Right tilt.
pitch=0.0,            # Pitch attitude.
heading=0.0,          # Heading.
skipskid=0.0,         # Slip/Skid indicator.
airspeed=62.0,        # Airspeed. Pass airspeed and altitude once; secondary values are calculated internally.
alt=50.0,             # Barometric Altitude.
vspeed=0.0,           # Vertical Speed.
trunrate=0.0,         # Turn Rate.
airspeedtrend=0.0,    # Airspeed Trend Vector.
ground_alt=0.0,       # Radio Altitude.
ground_alt_green=100, # Radio Altitude Green Zone limit. Display starts at 2x this value.
ground_alt_amber=50,  # Radio Altitude Amber Zone limit.
ground_alt_red=20,    # Radio Altitude Red Zone limit.

###### Flight Alerts (Arbitrary Text)
redalert="",          # Red Alert Message.
amberalarm="",        # Amber Caution Message.

###### Autopilot Indications
sethdg=0.0,           # AP Target Heading.
setairspeed=0.0,      # Autothrottle Target Speed.
setvspeed=0.0,        # AP Vertical Speed.
setalt=0.0,           # AP Target Altitude.

###### Target Bugs
target_on=1,          # Toggle target indicators overlay on PFD.
targethdg=0.0,        # Target Heading Bug value.
targetpitch=0.0,      # Target Pitch Bug value.

###### Flight Director (FD)
fd_on=1,              # Toggle Flight Director display.
fdx=0.0,              # Flight Director X-axis command.
fdy=0.0,              # Flight Director Y-axis command.

###### Flight Path Vector (TRK/FPA)
trk_on=1,             # Toggle Flight Path Vector (TRK) display.
trkhdg=0.0,           # Track Heading.
trkpitch=0.0,         # Track Pitch (Flight Path Angle).

###### Landing System (ILS)
ls_on=1,              # Toggle Landing System (LS) display.
loc=0.0,              # Localizer (LOC) deviation.
gs=0.0,               # Glideslope (GS) deviation.

###### Red Limits (Max operational parameters)
max_airspeed=320.0,   # Max allowable airspeed (Red tape start).
min_airspeed=40.0,    # Min allowable airspeed (Red tape start).
max_alt=1640.0,       # Max allowable altitude.
min_alt=30.0,         # Min allowable altitude.
max_vs=2500.0,        # Max vertical speed.
min_vs=-2500.0,       # Min vertical speed.

###### Protection/Caution Values (Amber)
p_max_airspeed=300.0, # Approach max speed (Amber warning).
p_min_airspeed=60.0,  # Approach min speed (Amber warning).
p_max_alt=400.0,      # Approach max altitude (Amber warning).
p_min_alt=90.0,       # Approach min altitude (Amber warning).
p_max_vs=1500.0,      # Approach max VS (Amber warning).
p_min_vs=-1500.0,     # Approach min VS (Amber warning).
sf_airspeed=140.0,    # Reference speed bug (e.g., for Flap speed).

###### Text Annotations
text_northwest = "SPD(kts:m/s) ALT(ft:m)\nAP 1+2 NET",              # Top-left text (Airspeed area).
text_northeast = "SPEED - ALT(GS) - HDG(LOC)\nGPS & ADIRS 1013hPa", # Top-right text (Altitude area).
ais_amber_alarm = "",                                               # AIS Center Amber Caution text.
ais_red_alert = "",                                                 # AIS Center Red Alert text.
```

## Environment Setup

Execute:

```bash
pip install -r ./requirements.txt
```

Or manually install the dependencies (versions do not need to match strictly):

```requirements
pyside6==6.10.1
pyside6_addons==6.10.1
pyside6_essentials==6.10.1
```

## Usage

### Direct Launch

```bash
python pfd-main.py
```

### Development & Debugging

It is recommended to use VSCode with the provided configuration in `.vscode/launch.json`. You can launch the debugger via the Debug tab in the left sidebar. This configuration sets the environment variable `"NO_GL": "1"` to disable GPU acceleration, which generally results in faster startup times during development.

## Configuration & Commands

### Hardcoded Configurations

Certain settings are currently static and must be modified in the source code. These include:

- Scaling factor
- Animation frame rate
- Color themes
- Multicast address (Custom protocol, detailed below)
- Multicast listening port
- Packet headers for UDP messages

### Real-time Updateable Configurations

As listed in the "Checklist" above, nearly 50 parameters can be updated in real-time.

There are two methods to control the PFD:

#### 1. Command Input via Shell

You can type commands directly into the interactive terminal after the application starts. For example, to set the roll to a 20-degree right bank:

```bash
command > roll 20
```

- Every command consists of the **Command Name** and **One Parameter** (All controllable items are flat; there are no multi-parameter commands).
- For Boolean values, use `0` or `1`.
- For String inputs, use a double underscore `__` to represent a space `" "`.
- Entering `\n` is equivalent to pressing Enter.

#### 2. JSON Protocol via UDP

This method supports more complex control scenarios compared to other open-source libraries.

First, verify the configuration in the PFD code:

```python
MCAST_GRP = '224.1.1.1'  # Multicast address to listen on
MCAST_PORT = 13161       # Listening port. Allows multiple programs on one machine to listen simultaneously (e.g., PFD, ND, ECAM, MCDU console).
pfd_udp_ID = 'pfd_1'     # Identifier for the current program
```

**Important:** The `pfd_udp_ID` is critical. The PFD will only process messages where the `dest` field in the JSON contains this ID. Otherwise, the message is ignored.

Next, send a test packet to `224.1.1.1:13161` using an external program (e.g., your flight controller or a simple UDP sender). Below is an example with comments explaining the fields:

```json
{
    "dest": [ // The 'dest' field routes the message. Since multiple apps join the multicast, this filters who should receive it.
        "pfd_1", // Matches the 'pfd_udp_ID' configured in this PFD.
        "AP_1" // Example: Another program (like an Autopilot) might also need this data.
    ],

    // Excluding 'dest', the remaining fields are flattened to leaf nodes and applied sequentially.
    "ais": { // Nested dictionaries are allowed for organization.
        "roll": 10, // Sets Roll.
        "pitch": -10, // Sets Pitch.
        "heading": 10 // Sets Heading.
    },
    "speed": {
        "airspeed": 130 // Sets Airspeed.
    },
    "not_in_cmd": 12345 // Non-existent commands are safely ignored (logs will show an error if sent).
}
```

Upon sending, the PFD updates instantly.

**Note on Nesting:** The hierarchy in the JSON **does not matter**. The logic automatically flattens the structure until it reaches a key-value pair where the value is not a dictionary. These leaf nodes are then executed as commands. Effectively, the JSON above is translated into:

```bash
roll 10
pitch -10
heading 10
airspeed 130
not_in_cmd 12345 # Command not found, ignored.
```

Log output:

```log
[info]  Set roll to 10
[info]  Set pitch to -10
[info]  Set heading to 10
[info]  Set airspeed to 130
[error] unknow command: not_in_cmd
```

**Why this approach?**

1. **Atomic Logic:** The PFD UI logic is flat (single command, single update). Even with JSON, updates are executed sequentially but appear instantaneous.
2. **System Compatibility:** If the PFD is part of a larger cockpit system, other components (like the Autopilot) might prefer nested data structures (e.g., grouping all attitude data under `ais`). This approach allows the PFD to ingest complex system-wide JSON structures by simply extracting and flattening the relevant leaves, avoiding the need for duplicate data streams or complex parsing logic within the PFD.

> *Tip:* For debugging convenience, the UDP handler includes a pre-processor that strips C-style comments. You can send JSON with comments (like the example above), and it will still parse correctly.
> In addition, the PFD process cannot be closed using UDP commands.

### Command Usage Notes

- **Persistence:** Any parameter not mentioned in the Shell command or JSON payload remains unchanged.
- **Error Handling:** Invalid commands are ignored, and a warning is printed to the terminal.
- **Fuzzy Matching:** The system implements **Fuzzy Search & Bidirectional Matching**:
    1. **Bidirectional Prefix:** If you type `rol 20`, it matches `roll`. If you type `rolabcd`, it assumes a typo and also matches `roll`. Conflicts trigger an error.
    2. **Type Overwriting:** Parameters are automatically cast to the required type (`int`, `float`, `str`) defined during initialization. This is why initial values in the code must have decimal points (e.g., `airspeed=0.0`)—initializing as `0` would lock it as an integer, causing precision loss during updates. (However, sending `"airspeed": 130` in JSON is fine; it will be cast to float automatically).

## Additional Notes

- I have only implemented features I considered critical; non-essential features were omitted.
- The codebase may contain some unused snippets.
