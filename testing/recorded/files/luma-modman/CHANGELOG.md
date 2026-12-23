# Changelog

Player-facing changes per release. The section for a version opens its GitHub release notes and
the in-app "What's new" page.

## 0.28.0

- Notices no longer take over the window. In the desktop layout a notice (a game scan result, an update check, "mods are in the game", errors...) used to spread a grey panel over the whole app until it faded. They're now small toasts in the bottom-right corner, above the status bar, and everything behind them keeps working.
- Toasts stack (up to four, newest at the bottom), and the same notice twice refreshes the one showing instead of piling up. Hover one to keep it, click it to dismiss it. Errors stay a little longer and show in red; the status bar and the log still keep every notice.
- In the controller layout notices stack the same way above the hint bar, and never take a button press or a touch.
- Fitting the theme: the Dossier theme shows them as hairline frames with crosshair corners, a mono "OK / NOTE / ERR" tag and one coloured stripe, no shadow.
- Notices that only reported a result are toasts now: a modpack export (with the folder it went to) and a modpack import with nothing left to fetch by hand. Questions and confirmations (delete, uninstall, Steam restart steps, imports with mods to fetch) stay dialogs.

## 0.27.0

- New theme: **Dossier** (Settings > Appearance > Theme). Ink and paper neutrals with one Signal red used for only a few marks per screen, square frames with a single cut corner, 1 px hairlines with "+" crosshair corners instead of glow and shadows, Instrument Serif headlines, JetBrains Mono caps labels and Inter body text, numbered section headers ("01 SETUP") and numbered tabs.
- Its background is a dot-matrix "photon field": a deep-space scene of a halftone planet struck by a beam that splits into rays, an orbit ring, a far moon, stars and faint nebula dust. It's drawn once into a single image, so it costs almost nothing on a Steam Deck. The only motion is one red ray with a slow pulse on an 8 second loop, and that stops while a game runs, while Luma is in the background, or with Animations or Animated background off.
- Settings > About shows a scannable barcode of the build (version and platform) in this theme.
- The accent colour row recolours Dossier's Signal red, and the theme has its own soft click sounds.
- Works the same in the controller and desktop layouts: the desktop layout gets the same palette, fonts, frames and photon field behind translucent panes.

## 0.26.0

- Desktops, launchers and file managers on Linux can now call Luma:
  - `luma games --json` lists the installed games as JSON (key, title, store, Steam app id, whether it can be modded, folder). It scans the same way as `luma games` and writes nothing.
  - `luma open <game>` brings Luma up on that game's mods, starting it if it isn't open. A game Luma doesn't know opens the game list with a short note instead.
  - `luma install <archive> [--game <game>]` hands a mod archive to Luma, which asks which game it's for (already picked when you name one, or when only one of your games can be modded) and installs it the same way as a download, install options included, only after you confirm in the window.
  - All of this works the same in the controller and desktop layouts. Windows is unchanged.
- Copies of Luma installed from a distribution package (marked by `/usr/share/luma/packaged`, or `LUMA_PACKAGED=1`) hide Luma's own updater: the package manager updates them.

## 0.25.2

- "Copy the launch option" now really pastes in Steam's Game Mode. Game Mode runs Steam and Luma on separate displays, so Steam never saw what Luma copied and pasting gave only a "v". Luma now holds the copied text on every display of the session (Steam's included) for half an hour, or until you copy something else. Nothing extra needs to be installed.

## 0.25.1

- Fixed: after "Set it up for me" and a Steam restart from Game Mode, the launch option still wasn't set. Luma waited for Steam's launcher script to exit, but that script stays running while Steam restarts. Luma now watches the Steam client itself and writes the launch option in the moment between the client closing and starting again.
- The helper that waits for Steam now runs as its own background service (systemd-run), so Steam closing can't take it down along with Luma.
- The helper keeps its own log (logs/steam-helper.log, next to the app log), so you can see what it did.

## 0.25.0

- Luma no longer restarts Steam itself. Restarting Steam from an app could leave Game Mode on a black screen. Now "Set it up for me" does all of the setup at once (Proton DLL overrides and runtimes) and asks you to restart Steam yourself, with the steps for Game Mode, a desktop session or Windows. A small helper writes the launch option the moment Steam closes, so it's in place when Steam comes back. This works the same in the controller and desktop layouts.
- Mods installed while Steam is running get their launch option the next time you close or restart Steam, even while Luma isn't open.
- "Add Luma to Steam" works the same way, so it now works from Game Mode too: restart Steam when Luma asks and the shortcut is there.
- "Copy the launch option" holds up in Game Mode, where pasting used to give only a "v": the text also goes to the system clipboard tools (wl-copy, xclip) and stays there after Luma closes. If Steam still won't paste it, "Set it up for me" writes it for you.
- CLI: `luma steam-setup --wait` and `luma steam-add --wait` wait for you to close or restart Steam, then do their work.

## 0.24.0

- Every common mod archive unpacks with nothing extra installed, on SteamOS, Bazzite and Windows alike: .zip, .7z (including BCJ2 and zstd), .rar from old RAR to RAR5 (solid too), .tar and .tar.gz/.xz/.bz2/.zst/.lz, and single .gz/.xz/.bz2/.zst files. Luma no longer depends on bsdtar or 7-Zip being on the system; it only falls back to them for rare packing methods.
- Split archives: pick or drop any part (.part1.rar, .part02.rar, .r00, .7z.001, .z01) and the whole archive installs once. Only the first part shows in the file lists, and a missing part is named.
- Downloads that wrap the real archive (a .zip holding just the mod's .7z and a readme) are unwrapped by themselves.
- Japanese and other non-English file names in old zips come out right instead of garbled, and names Windows can't hold are fixed up there.
- Clear messages instead of tool output: a password-protected archive, a download that didn't finish, a web page saved as a .zip, or not enough free space to unpack each say what to do.
- Files without an archive name that are archives inside (some sites' downloads) are unpacked too.
- Battle Brothers and Euro Truck / American Truck Simulator: mods those games load as .zip or .scs go in as they are instead of being unpacked.

## 0.23.0

- GTA support: San Andreas (classic), San Andreas Definitive Edition, GTA IV Complete Edition, and GTA V in both editions, Legacy and Enhanced, each with its own profile.
- Three GTA mod sites in Browse, in both layouts: GTA5-Mods.com, GTAinside (direct downloads, no account) and LibertyCity (browse in Luma; files come only from its own page, so Luma opens it there and "Add the downloaded file" installs it). Sites that download as they are now come before Nexus without an account.
- New loaders, fetched and installed by themselves when a mod needs them: Ultimate ASI Loader for 32-bit games, CLEO 5, Mod Loader, CLEO Redux, Script Hook V .NET (nightly, for Legacy) and Script Hook V .NET Enhanced, FusionFix and IV-SDK .NET. Script Hook V covers both GTA V editions. Simple Mods Loader (GTA V's mods folder) is linked from its page.
- San Andreas: every mod gets its own folder in modloader, so nothing in the game is overwritten. Luma checks for the 1.0 game the mods need and, when it's missing, downloads and starts the open-source San Andreas downgrader for you.
- GTA V: flat .asi plugins go next to the game and .NET scripts into scripts; the game starts with BattlEye off for story mode. GTA IV: FusionFix is installed first and .asi plugins go in its plugins folder.
- Proton, done for you on Linux: the DLL overrides loaders need are written into the game's prefix (they hold however the game starts), the Steam launch option is set by itself whenever Steam is closed ("Set it up for me" restarts Steam once to do it now), and .NET Framework 4.8 and the Visual C++ runtime are added to the prefix with Protontricks for loaders that need them. Applies to every game and loader, not just GTA.
- Smoother big mod lists: loader files that mods bundle (an extra dinput8.dll or vorbisFile.dll ASI loader, an older CLEO.asi, ScriptHookV.dll or Script Hook V .NET) are left out and the mod is marked as needing Luma's loader, and when two San Andreas mods bring the same .asi or CLEO script only one copy goes in, with no trip to Conflicts needed (you can still pick which one there).
- If you made your own stand-in profile for a game Luma now supports itself (San Andreas, San Andreas DE, GTA V Enhanced), it's kept as .json.old and the built-in profile is used.
- New CLI command: `luma steam-setup [--restart]` sets the launch options of every game with mods.

## 0.22.0

- Mod loaders install themselves. When a mod needs a loader or script extender, Luma sees it in the mod's files (an SKSE plugin, a .reds script, a UE4SS Lua mod, an ArchiveXL .xl file) or in the requirements its site lists, downloads the newest official release and installs it with the mod, loaders it needs first (RED4ext before ArchiveXL). A message says what came along. Turn it off under Mod loaders if you'd rather pick yourself.
- 42 loaders, up from 30, and 33 of them now install by themselves (3 before): SKSE64, SKSE, F4SE and FOSE from their own sites; SFSE, xNVSE, xOBSE, MWSE; the whole Cyberpunk 2077 stack (Cyber Engine Tweaks, RED4ext, redscript, ArchiveXL, TweakXL, Codeware); REFramework with the right build for each RE Engine game; BG3 Script Extender; the new Divinity: Original Sin 2 Script Extender; Mod Engine 2 (Elden Ring, Dark Souls III) and Mod Engine (Sekiro, Dark Souls Remastered); Script Hook V and RDR2; Ultimate ASI Loader; SMAPI (unpacked from its installer, Linux or Windows build); BLSE for Bannerlord; BepInEx 6 for IL2CPP games; Northstar, Lovely, GDWeave, Hell2Modding.
- Mod loaders page: every loader of the game with its state, version and which mods need it; install, update, open its website or remove. Controller mode: Mods → Mod loaders. Desktop: Mods → Mod loaders… (Ctrl+L). Missing ones also show as a banner on the Mods page.
- Check for updates and Update all include loaders.
- Elden Ring and Dark Souls III start through Mod Engine 2 with its config pointed at your mods folder; Stardew Valley starts through SMAPI on Linux and Windows.
- Baldur's Gate 3: Luma writes modsettings.lsx while mods are in, so .pak mods are on, in your mod order, after the game's own modules and anything the in-game mod manager added. It's put back when the mods come out.
- The Witcher 3: mods keep their modXxx folder (archives with just content/ get one), and Luma warns when two mods change the same script, with a button for Script Merger (now a known tool).
- UE4SS Lua and C++ mods go to ue4ss/Mods next to the game's program, with enabled.txt, instead of the pak folder. Cyberpunk mods packed as just .archive, .xl or .reds files go to the right folders.
- Fixed: mods packed as just SKSE/Plugins (and F4SE, meshes, bin/...) were unpacked into the wrong folder.
- Modpacks: loaders in a pack are fetched from their official release on import.

## 0.21.0

- Luma speaks Swedish and German: Settings → Layout → Language (both layouts). "Automatic" follows your system's language. The menus change at once, no restart. Mod names and descriptions stay as their sites have them.
- Translators: every built-in text is in data/translations; see docs/translating.md to add a language.

## 0.20.0

- Nexus Mods collections: paste a collection's link (Mods → Import a Nexus collection in controller mode, File → Import Nexus collection… on the desktop), or press the mod manager button on a collection's page. Luma shows what it holds and imports it into a new profile, in the exact file versions the collection lists, with or without its optional mods. Your other profiles don't change.
- Premium accounts get every mod downloaded. Free accounts press "Mod Manager Download" on the website once per file (Nexus's rule for free accounts); Luma lists each with a link straight to its download, and every file takes its place in the profile as it arrives.
- Not yet carried over from a collection: the curator's installer (FOMOD) picks, which you choose as each mod installs, and their plugin rules; press Sort plugins after importing.

## 0.19.0

- Drop mods on Luma: drag archives, unpacked mod folders or single mod files from your file manager onto Luma's window and they install for the game you have picked, one after another (installers open as usual). Drop a .lumapack to import it. Works in both layouts.
- Install a mod you unpacked yourself: "Install this folder as a mod" while browsing a folder in controller mode, Mods → Add mod from folder… (Ctrl+Shift+O) on the desktop. Luma keeps a copy, so you can move or delete the original.
- Mods left in a game: if Luma or the game's launch was stopped before the mods came out (or you put them in by hand last time), Luma says so when it starts and offers to take them out, so Steam updates, file checks and online play don't meet a modded game by surprise. "Leave them in" keeps them and stops asking until next time.

## 0.18.0

- Own saves per profile, like MO2's profile-specific saves: turn on "Own saves for this profile" and, while that profile's mods are in, the game's save folder is the profile's own, so a different mod list never loads (and breaks) your other playthroughs. Start it empty or with a copy of your current saves. The game's own saves come back when the mods come out.
- Own game settings per profile: the profile keeps its own copies of the game's INI files (Skyrim.ini, SkyrimPrefs.ini and the like), so an ENB or performance profile can have different settings. Changes the game makes are kept with the profile.
- Both are for Skyrim (LE, SE/AE), Enderal SE, Oblivion, Fallout 3, New Vegas, Fallout 4 and Starfield. Where: under the profile picker on the Mods page in controller mode, the Mods menu on the desktop.
- A mod's files: see every file of a mod, folder by folder, and hide files or whole folders so they stay out of the game (an optional texture set, a readme, a plugin you don't want). Hidden files are left out of conflicts too, and stay hidden through updates. Where: Files on a mod's page in controller mode; Files… in a mod's right-click menu on the desktop, as a tree with tick boxes.

## 0.17.0

- Separators, like MO2's: add a named separator anywhere in the load order to group mods (Add a separator on the Mods page, "Add separator above" on a mod; Mods → Add a separator… or a row's right-click menu on the desktop). Rename, remove or move them like mods; they don't change what goes in.
- Categories: give any mod a category. The desktop has a Category column, the filter matches categories, and controller mode can sort by category.
- Notes on any mod (shown with ✎ in the desktop list and in the mod's details), and rename a mod to what you call it. Updates still match it by the site's own name, and the name, notes and category are kept across updates.
- Rename a profile (Mods page in controller mode, the Rename… button next to the profile on the desktop).
- Controller mode: a mod's page scrolls, and has Move to top/bottom and Open mod folder.

## 0.16.0

- Tools, like MO2's executables: run xEdit, LOOT, BodySlide, Outfit Studio, Nemesis, Pandora, FNIS, DynDOLOD, TexGen, Wrye Bash, Synthesis or any other program with your mods in. Luma puts the mods in, starts the tool (on SteamOS and Bazzite inside the game's own Proton prefix, with the Proton Steam uses for the game, so it sees the same Data folder and plugin list), and takes the mods out when you close it. What the tool writes (patches, meshes, behaviour files) lands in Overwrite.
- Tools that come as mods (BodySlide, Nemesis) or that you unpacked into Downloads or the game folder are found for you; add one with a single press, or pick any program. Known tools get the arguments they need (xEdit is pointed at the Data folder, LOOT at the game).
- LOOT: when it closes, the plugin order it saved becomes your plugin order for the profile.
- Where: Mods → Tools in controller mode; the Tools menu (with a Run entry per tool), the Tools… toolbar button or Ctrl+T on the desktop; `luma tool GAME NAME` from a terminal.

## 0.15.0

- Plugins, deeper: Luma now reads each plugin's header, so ESP files flagged as masters load with the masters and light (ESL-flagged) plugins are known as light. The Plugins list shows each plugin's type and the masters it needs, and warns when a master is missing or turned off (the game would crash at start), when a plugin loads before a master it needs, and when more full plugins are on than the game can load (254).
- Plugins can be moved on their own, apart from their mods: A on a plugin → Move up/down in controller mode, Move up/down buttons or Ctrl+Up/Down on the desktop. "Sort plugins" puts every plugin after the masters it needs, changing as little as possible; "Follow the mod order again" forgets the order you set. The order is kept per profile and carried in modpacks.
- Controller mode, same as the desktop: "Add a mod from a file" can browse any folder (home, Downloads, Desktop, SD cards and USB drives on the Deck, every drive on Windows), not just the newest files in Downloads. The load order has "Find a mod" (filter by name) and "Sort by" (name, site, version, conflicts, updates first, off first). Mods → "Open a folder" opens the game, mods or Overwrite folder, and Settings → About opens Luma's own folders and the log file.
- Desktop: the On column sorts too (off first), and File → Open Overwrite folder.

## 0.14.0

- Overwrite, like MO2's: files the game or a tool makes while your mods are in (configs, generated patches, BodySlide or Nemesis output, logs next to mod files) no longer stay behind in the game folder. When the mods come out, Luma moves them to the game's Overwrite and puts them back in last every time, so they win over every mod. Saves and the game's main folder are left alone. See and manage them under Mods → Overwrite in controller mode, or the Overwrite banner and Mods → Overwrite… on the desktop: make a mod of them, or delete them.
- Fixed: when the game saved over a mod's file (replacing it instead of writing through it), taking the mods out left that file in the game folder and the game's own copy stuck in Luma's backup folder. The changed file now goes to Overwrite and the game's copy is put back.
- On Windows, mod files copied in (no symbolic links) that the game changes are kept in Overwrite too, instead of being lost when the mods come out.

## 0.13.0

- Update all: one button downloads every mod update Check for updates found (Mods in controller mode, the toolbar and Mods menu on the desktop). Mods a site only lets you get from its website (free Nexus accounts, some CurseForge authors) are counted so you can update them one by one.
- Touchscreen: hold a mod in the load order for a moment to pick it up, drag it up or down, and let go to drop it there.
- Folder paths in Settings and Downloads are shorter: `~/.local/share/luma/mods` on Linux, `%LOCALAPPDATA%\Luma\mods` on Windows (the full path shows on hover in the desktop layout).
- Fixed: in controller mode the Mods page of a game with many options could grow taller than the screen after a change, so its bottom (the load order) couldn't be scrolled to.
- Windows builds are code-signed once the project's signing certificate is set up.

## 0.12.0

- Conflicts: see every file that more than one of your mods has, which mod's copy goes in, and pick another winner per file, MO2-style. The pick is kept per profile and beats the load order. Both layouts: Mods → Conflicts in controller mode, Mods → Conflicts… (Ctrl+K) or a mod's right-click menu on the desktop, where several rows can be picked at once. A mod's own page has "Make it win all of these".
- Modpacks carry your picked winners and the plugins you turned off.

## 0.11.0

- FOMOD installers. Mods that come with install options (body types, textures, patches for other mods) now show their steps: pick the options with pictures and descriptions, step by step, and only the files you chose are installed. Options that need a plugin you don't have are marked, and recommended ones are picked for you. Works from Downloads, "Add a mod from a file" and modpacks, in both layouts.
- "Change install options" on an installed mod runs its installer again with your earlier choices filled in. Modpacks keep each mod's choices, so the people you share them with get the same setup.

## 0.10.0

- Plugins for Bethesda games. Skyrim (both editions), Enderal, Fallout 3, New Vegas, Fallout 4, Starfield and Oblivion: while mods are in the game, Luma writes plugins.txt (and loadorder.txt for Skyrim 2011, or file dates for the older games) so the plugins of your enabled mods load, masters first, in your mod order. Plugins you didn't install through Luma keep their place and state, and the game's own file is put back when the mods come out.
- A Plugins list in both layouts (Mods → Plugins, or Ctrl+P on the desktop) shows the load order and turns single plugins on or off.
- Archive invalidation is now actually set while mods are in (Fallout 3, New Vegas, Fallout 4, Fallout 76, Starfield, Oblivion), so replaced textures and meshes show up.

## 0.9.0

- Modpacks. Export a game's profile as a .lumapack file and share it: as a download list (everyone gets each mod from its site), or full, with the mods that may be passed on inside. Importing makes a new profile in the pack's load order on Linux, SteamOS and Windows alike: mods inside install straight away, the others download from their sites, and anything that has to be fetched by hand (free Nexus accounts, for example) is listed with a link. Both layouts have it: Mods → Import/Export in controller mode, File → Import/Export modpack (Ctrl+I, Ctrl+E) on the desktop.
- Mods of a profile that haven't arrived yet are shown with a way to forget them.
- Command line: `luma pack export` and `luma pack import`.

## 0.8.0

- A real desktop layout. Outside Game Mode, Luma is now a traditional mod manager window: menu bar and toolbar, your games on the left, the load order as a table with on/off checkboxes, sortable columns, drag-and-drop reordering and right-click menus, a details pane for the selected mod, and the app log at the bottom. Browse, Downloads and Settings are desktop views too, and questions and setup open as ordinary dialog windows. No controller button prompts anywhere.
- The controller layout is unchanged, and both layouts have the same features. Switching between them in Settings → Layout restarts Luma.
- Profiles can be deleted (in both layouts).
- Settings → Mod sites: set up your Nexus Mods, CurseForge and mod.io keys in one place.

## 0.7.0

- A desktop layout: a resizable window with more on screen, right-click for a row's options, and keyboard shortcuts (Ctrl+1–4 tabs, Ctrl+F search, Ctrl+Up/Down to reorder mods). It's on automatically outside Game Mode; change it in Settings → Layout.
- Script extenders install as mods: download SKSE, F4SE, SFSE, OBSE, xNVSE or FOSE, then choose "Add a mod from a file". Starting the game from Steam with Luma's launch option then goes through the extender.
- Add a mod from a file: install any mod archive from Downloads or the Desktop.
- 28 more games, 165 in all. New moddable ones include ARK: Survival Evolved, Lies of P, Silent Hill 2, Grounded, Manor Lords and Divinity: Original Sin 2. Games with anti-cheat, like Honkai: Star Rail, Fortnite and Helldivers 2, are listed with the reason they can't be modded.

## 0.6.0

- Luma for Windows: download `Luma-windows-x86_64.zip` and double-click "Install Luma.cmd". Same app, same controls, on desktops and Windows handhelds (ROG Ally, Legion Go, MSI Claw).
- On Windows, games are found in Steam (every library), the Epic Games Launcher, GOG Galaxy and Heroic. Mods that go in Documents or AppData use your own folders.
- On Windows, the Steam launch option, Nexus "Mod Manager Download" links, Add Luma to Steam, and in-app updates with rollback all work as on Linux.
- Games started through a launcher or script extender keep their mods until the game itself closes.

## 0.5.0

- First release: download `Luma-linux-x86_64.tar.gz` and run `./install.sh`. Luma installs to ~/Applications/Luma with a menu entry.
- Add Luma to Steam, with its own library art, from the installer or Settings → Updates, so it opens from Game Mode.
- Updates install from inside the app, and the previous version is kept for rollback.
- A new icon.

## 0.4.0

- Downloads install themselves for their game. Mods are kept in Luma's folder, never mixed into the game's.
- The Mods tab shows the load order: turn mods on and off (Y), move them up and down, and see which files later mods replace.
- Profiles: separate sets of mods for the same game, switched in one step.
- Start with mods from Steam: one launch option links the mods in at every start (Game Mode too) and takes them out when the game closes. Or put them in now and take them out later.
- Loaders (BepInEx, MelonLoader, UE4SS) install from their official releases with the first mod.
- Missing required mods are flagged and fetched from Thunderstore in one go.
- Check for updates, update in place, and roll back to the previous version you downloaded.
- Dead as Disco: add maps downloaded from DiscoMaps straight into the game's song folder.
- Command line: `luma run`, `luma deploy`, `luma undeploy` and `luma mods`.

## 0.3.0

- Browse and search Thunderstore, Nexus Mods, mod.io and CurseForge for the game you're modding: sort by popular, updated or new, filter by category, and load more as you scroll.
- Mod pages with the description, pictures, what the mod needs, every file and version, and a link to the mod's website.
- Downloads with progress, cancel and retry. Finished files are kept for reinstalling and rolling back.
- Guided setup for sites that need your own key (Nexus Mods, mod.io, CurseForge): open the key page, paste the key, and Luma checks it.
- Nexus Mods "Mod Manager Download" buttons send files straight to Luma. Premium members download right in the app.
- An on-screen keyboard for searching with a controller, with Paste for keys. A real keyboard and Steam's keyboard work too.
- Dead as Disco support, with a link to the DiscoMaps community map site.

## 0.2.0

- Finds your games: every Steam library (SD card too), Heroic (Epic, GOG, Amazon), Lutris, and their Flatpak versions, with Proton prefixes and cover art.
- Supports 136 of the most-modded PC games out of the box; games with anti-cheat or online bans are shown as not moddable, with the reason.
- Pick the game you're modding with View / Select: Mods, Browse and Downloads all work on that game.
- The Mods tab shows the game's setup: its loader, where mods go and how it runs.
- Browse lists only the mod sites that carry your game.
- Settings → Games: scan again, the full supported list, and your own game profiles.

## 0.1.0

- First build: the controller-first shell with Library, Browse, Installed, Downloads and Settings tabs.
- Eight themes with an accent picker, menu sounds, rumble and smooth animations.
- Works with a controller, touch and mouse.
