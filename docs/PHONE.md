# Try the app on your phone (same Wi-Fi as the laptop)

You need: the laptop and the phone on the **same Wi-Fi**, and the free **Expo Go** app on the phone
(Play Store or App Store).

## 1. Start the server (window 1)

```powershell
cd paala-pehredaar\backend
python local_server.py
```

If Windows asks whether Python may use the network, tick **Private networks** and press **Allow**.

## 2. Start the app (window 2)

```powershell
cd paala-pehredaar\app
npx expo start
```

A QR code appears in the window.

## 3. Open it on the phone

- **Android:** open Expo Go and tap **Scan QR code**, then scan the QR.
- **iPhone:** open the normal Camera, point it at the QR and tap the Expo Go banner.

The app finds the server by itself (it uses the laptop's address that Expo Go loaded from). Nothing to type.

## If something goes wrong

**The QR opens but the app says "Network request failed" or the crops never load**

Windows Firewall is blocking the server. Open PowerShell **as Administrator** once and run:

```powershell
New-NetFirewallRule -DisplayName "Paala Pehredaar dev" -Direction Inbound -Protocol TCP -LocalPort 8787,8081 -Action Allow -Profile Private
```

Also check that your Wi-Fi is set to **Private** in Windows (Settings → Network → Wi-Fi → your network → Private).

**Expo Go cannot open the QR at all ("could not connect")**

The laptop has more than one network address and Expo picked the wrong one. Find the Wi-Fi one:

```powershell
ipconfig
```

Look under **Wireless LAN adapter Wi-Fi** for **IPv4 Address** (for example `192.168.1.5`). Then start Expo with it:

```powershell
$env:REACT_NATIVE_PACKAGER_HOSTNAME = "192.168.1.5"; npx expo start
```

**No Expo Go? Use the phone's browser**

While `npx expo start` runs, press `w` once in that window, then open `http://<laptop IP>:8081` on the phone.
GPS does not work over plain `http` on a phone browser; search for your village instead.

## To remove the firewall rule later

```powershell
Remove-NetFirewallRule -DisplayName "Paala Pehredaar dev"
```
