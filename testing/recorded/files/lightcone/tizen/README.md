# Lightcone on a Samsung TV

This puts a **Lightcone** app on a Samsung smart TV from **2023 or newer** (Tizen 7+; the year is in
Settings → Support → About This TV, or the model code: `CU`, `DU`, `QN..C/D/F` and up). Older
Samsung TVs can install it, but their built-in browser is too old to show Lightcone's screens properly. The app connects to a
Lightcone Server that someone runs for you, and you watch from it with your normal TV remote.

You do this once, from a computer on the same Wi‑Fi as the TV. It takes about 15 minutes. After
that, Lightcone keeps itself up to date.

**You need:**

- The Samsung TV and its remote.
- A Windows PC, Mac or Linux computer on the **same network** as the TV.
- A free **Samsung account** (for TVs from about 2022 on). The installer asks you to sign in once,
  and you can make the account during that step.
- From the person who runs the server: the **server address** (something like
  `lumen.tail1234.ts.net`) and either a **pairing code** or a **user name and password**.

---

## 1. Turn on Developer Mode on the TV

1. On the TV, press **Home** and open **Apps**.
2. On the Apps screen, type **1 2 3 4 5** on the remote's number buttons.
   - No number buttons? Press the **123** button (or long-press the **mic/colour** button) to get
     numbers on screen, then type 12345.
3. A **Developer Mode** box appears. Switch it to **On**.
4. In **Host PC IP**, type your computer's IP address (see the box below), then press **OK**.
5. **Restart the TV:** hold the power button on the remote until the TV turns off and back on.
   If the computer can't find the TV later, unplug the TV from the wall for 15 seconds and plug it
   back in.

> **Finding your computer's IP address**
> - **Windows:** press Start, type `cmd`, press Enter, type `ipconfig` and press Enter. Use the
>   **IPv4 Address** line, for example `192.168.1.23`.
> - **Mac:** System Settings → Wi‑Fi (or Network) → Details → **IP address**.
> - **Linux:** run `hostname -I` and use the first address.

> **Also find the TV's IP address:** Settings → General (or Connection) → Network → Network Status →
> **IP Settings**. Write it down, for example `192.168.1.40`.

## 2. Download two things on the computer

1. **The Lightcone TV app:**
   [lightcone-tizen.wgt](https://github.com/TheRoben-Dev/Lightcone/releases/download/tizen-install/lightcone-tizen.wgt)
   (always the newest version). Save it somewhere easy to find, like your Desktop.
2. **Apps2Samsung**, a free installer for Samsung TVs:
   [github.com/Apps2Samsung/Apps2Samsung/releases](https://github.com/Apps2Samsung/Apps2Samsung/releases).
   Pick the newest **stable** version for your computer: the `.exe` (Windows), `.dmg` (Mac) or
   `.AppImage` / `.deb` (Linux). Install and open it.
   - Windows may warn "Windows protected your PC". Click **More info → Run anyway**.
   - On a Mac, if it says the app can't be opened, right-click it, choose **Open**, then **Open**.

## 3. Install Lightcone with Apps2Samsung

1. In Apps2Samsung, **select your TV**. It searches your network. If the TV isn't listed, type the
   TV's IP address from step 1.
2. Open **Settings** (Advanced options) and choose **Custom WGT**, then pick the
   `lightcone-tizen.wgt` file you downloaded. (If your version shows it elsewhere, look for
   "Custom WGT" or "Install your own .wgt".) Turn on **Open after installation** if it's offered.
3. Press **Install**.
4. **Samsung sign-in (newer TVs):** the first time, a browser window opens to sign in to your
   Samsung account. Sign in (or create the account), then go back to Apps2Samsung. It makes a
   certificate for your TV and remembers it, so you won't need to do this again.
5. Wait for "Installed". **Lightcone** now appears with your apps on the TV.

Stuck? See [Problems](#problems) below.

## 4. Connect to the server

1. Open **Lightcone** on the TV. The projector lamp lights up.
2. Type the **server address** you were given with the on-screen keyboard. Move with the arrow
   buttons and press **OK** for each key. The number buttons type numbers directly, **red** deletes
   and **green** connects. Lightcone fills in the rest, so `lumen.tail1234.ts.net` or
   `192.168.0.111` is enough.
3. Press **Connect**.
4. Lightcone asks you to **pair this TV**. Enter the pairing code you were given, or sign in with
   your user name and password.
5. Pick your profile in **Who's watching?** and you're in.

The TV remembers all of this. Next time, just open Lightcone.

## Using the remote

| Button | What it does |
| --- | --- |
| Arrows | Move around |
| OK | Open / select |
| Back | Go back. On the home screen it asks if you want to leave |
| Play/Pause, ⏩, ⏪, Stop | Control the film |
| Red | Change server (on the start screen) |

To **change server** later, press **Back** on Lightcone's home screen and choose **Change server**.

## Updates

- **Lightcone itself updates automatically.** The whole app comes from the server, so when the
  person running it updates, your TV gets the new version the next time you open it.
- **The TV app around it** rarely changes. When it does, Lightcone shows "New TV app" when it
  starts. Repeat step 3 with the newest
  [lightcone-tizen.wgt](https://github.com/TheRoben-Dev/Lightcone/releases/download/tizen-install/lightcone-tizen.wgt).
  Your server and sign-in are kept. Samsung doesn't allow sideloaded apps to update themselves,
  which is why this one step is manual.

## Problems

- **Apps2Samsung can't find or connect to the TV.** Check that Developer Mode is **On** and that
  **Host PC IP** is this computer's address (step 1). Then unplug the TV for 15 seconds. Some
  TVs want the IP typed backwards (`23.1.168.192` for `192.168.1.23`). Try that if nothing else works.
- **"Author certificate not match"**: an older Lightcone was installed with a different
  certificate. Uninstall Lightcone on the TV (Apps → Lightcone → hold OK → Delete) and install again.
- **"Invalid certificate chain"** or **"certificate" errors**: sign in to the Samsung account when
  Apps2Samsung asks, so it can make a certificate for your TV.
- **"Can't reach your server"** in Lightcone: check the address spelling, and ask the person who
  runs the server whether it's on and reachable from outside their home.
- **A film won't play or stutters**: tell the person who runs the server which film. The server
  converts files the TV can't play, and a slow internet line at either end can cause stutter.
- **Developer Mode turns itself off.** Some TVs switch it off after a while. Lightcone keeps
  working. You only need Developer Mode again to install an update.

---

*For the person running the server:* see [docs/remote-access.md](docs/remote-access.md) for making
the server reachable from other homes, and [docs/developer.md](docs/developer.md) for building,
signing and installing without Apps2Samsung.
