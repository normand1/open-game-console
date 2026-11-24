#!/bin/sh
# Shows the game on the TV (this stops the console menu). Keys: W A S D move, K = A, J = B, I = Start,
# U = Select, Esc = quit. An Xbox pad works too. Back to the menu: sudo systemctl stop kiosk; sudo systemctl start console
printf "#!/bin/sh\nexec /home/pi/box64-test/run-ahu.sh\n" > /home/pi/run-game.sh; chmod +x /home/pi/run-game.sh
sudo systemctl reset-failed kiosk 2>/dev/null; sudo systemctl start kiosk
