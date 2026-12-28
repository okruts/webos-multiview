# Home Assistant

An app that adds a device "TV Split Screen": a **Layout** select ("Off" ends the split), a **Swap** button and a **Status** sensor with the panes, their signals and the
last message as attributes. The TV does the work; this only passes commands on, over SSH with a key that can run nothing but `split.py`.

> Only its commands and entities are tested so far. It has not run on a live Home Assistant yet, so please report how it goes.

It needs webos-multiview on the TV, and the Mosquitto app.

1. In Home Assistant's app store open *Repositories*, add the address of this repository, and install **TV Split Screen**.
2. Enter the TV's address in its configuration and start it. Its log shows a key.
3. Allow that key once, from a computer: `./install.sh root@<tv address> allow "ssh-ed25519 AAAA... home-assistant-tv-split"`.

For automations, a whole command can be sent to the MQTT topic `webos-multiview/cmd`, written as after `split.py` in a terminal: `start 56 hdmi2 hdmi1`,
`start 1+2 hdmi2 hdmi1 hdmi3 pip=YouTube,br,s`, `sound 2`, `sound pip`, `pip tl l`, `full 1`, `swap`, `resume`, `stop`.
