#!/bin/sh
# Shows Spelunky Classic HD (x86-64 Linux build on Box64 0.4.4) on the TV. This stops the console menu.
# Keys: arrows move, Up enters a door, Z jump, X whip, Esc = pause menu with QUIT.
# For the native ARM64 build instead (no Box64): use run-sch-arm64.sh in the line below.
# Back to the menu afterwards: sudo systemctl start console
printf '#!/bin/sh\nexec /home/pi/box64-test/run-sch-x64.sh\n' > /home/pi/run-game.sh; chmod +x /home/pi/run-game.sh
sudo systemctl reset-failed kiosk 2>/dev/null; sudo systemctl start kiosk
