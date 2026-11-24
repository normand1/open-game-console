#!/bin/sh
# Shows Sonic Time Twisted (its Linux build, on Box64 0.4.4) on the TV. This stops the console menu.
# Keys: arrows move, A / S / D jump, Enter = Start, Esc = pause. Quit: title menu -> Exit -> Yes.
# Back to the menu afterwards: sudo systemctl start console
printf "#!/bin/sh\nexec /home/pi/box64-test/run-stt-linux.sh\n" > /home/pi/run-game.sh; chmod +x /home/pi/run-game.sh
sudo systemctl reset-failed kiosk 2>/dev/null; sudo systemctl start kiosk
