circuit-simulator
=================

This is a version of Paul Falstad's circuit simulator (original available at <http://www.falstad.com/circuit/>) with the following improvements:

* fixed import/export when running as an applet
* it is now possible to save/load to/from a file when running as an application
* the circuits that appear in the "Circuit" menu may now be bundled with the jar file.
* many interface improvements: double click to edit, Delete key to delete a component, cursor changes to crosshairs when in place mode, Esc goes back to move/interact mode, ...
* separated keyboard shortcuts from dump types (this makes it easier to configure shortcuts without changing the file format)
* WireElm is now a subclass of ResistorElm (without this change, whenever you use two switches in parallel, you get the error "voltage source/wire loop with no resistance")
* some cosmetic improvements (like starting with a white background as default)

compiling and building
----------------------

If you have make installed, just `cd` to the *src* directory and run `make`, followed by a `make jar`

If not, compile with `javac *.java` and build the jar file with `jar cfm circuit.jar Manifest.txt *.class *.txt circuits/`

running
-------

As an application: `java -jar circuit.jar`

quickstart (recommended)
------------------------

- Default launch (desktop shortcut): `Circuit Simulator.lnk`
- Portable launcher hub: `run-circuit-simulator.bat` (single menu for launch/config/repair)
- Portable installer helper (creates desktop shortcut): `install-portable.bat`
- Change startup mode (native/java/web):
  - `powershell -NoProfile -ExecutionPolicy Bypass -File .\run-circuit-simulator.ps1 -Configure`
- Native no-server build:
  - `powershell -NoProfile -ExecutionPolicy Bypass -File .\build-circuitjs-native.ps1`
- Web offline build:
  - `powershell -ExecutionPolicy Bypass -File .\build-circuitjs-offline-web.ps1`

The launcher prefers `dist\circuitjs-offline-web-release.zip` when present.

Modern app-style mode
---------------------

For a web-style experience closer to https://www.falstad.com/circuit/circuitjs.html,
set as the default launcher:

- `Circuit Simulator.url`

`Circuit Simulator.url` opens the hosted app in a web shortcut and uses the
Falstad icon.

To install/recreate desktop shortcuts with the same look:

- `powershell -ExecutionPolicy Bypass -File .\configure-circuit-launchers.ps1`

This creates/refreshes:

- `Circuit Simulator.lnk` (default native offline mode when built)

By default, only the single `Circuit Simulator.lnk` shortcut is kept (for a cleaner setup).
That launcher uses `run-circuit-simulator.ps1`, which starts the most stable local mode first
(native -> Java -> offline web fallback).

To change startup mode/preferences:

- `powershell -NoProfile -ExecutionPolicy Bypass -File .\run-circuit-simulator.ps1 -Configure`

This opens a small options window (with console fallback if GUI is unavailable).

Inside the Java app, there is also a top-bar `Settings` menu with a `Launch`
selector (`Native`, `Java`, `Web`) that updates the same startup config file.

If you want all variant shortcuts as well, run:

- `powershell -ExecutionPolicy Bypass -File .\configure-circuit-launchers.ps1 -CreateVariants`

That also creates:

- `Circuit Simulator (Web).lnk` (isolated web-app mode)
- `Circuit Simulator.url` (fallback when a supported browser path is unavailable)
- `Circuit Simulator (Simple View).lnk` (same URL with `hideSidebar=true`)
- `Circuit Simulator (Offline).lnk` (native offline mode when available, otherwise Java local mode)
- `Circuit Simulator (Native).lnk` (native offline mode, when built)
- `Circuit Simulator (Startup Options).lnk` (startup mode configuration)

Use `-SimpleView` to make the default web shortcut start with `hideSidebar=true`:

- `powershell -ExecutionPolicy Bypass -File .\configure-circuit-launchers.ps1 -SimpleView`

Need command-line launch behavior?

- `run-circuitjs-app.bat`

That launcher opens app-style mode on Chrome or Edge (`--app`) using an isolated
profile folder, so it behaves like an independent web app window without your
normal tabs/session. If neither browser is found, it falls back to your default browser.

If you want a cleaner web UI, use the existing app Options menu controls like
`hideSidebar` / `hideMenu` to tune visibility.

Offline desktop mode
--------------------

For a fully offline local app with no browser dependency, use:

- `run-circuitjs-native.bat`

or run the native executable directly:

- `dist-native\Circuit Simulator\Circuit Simulator.exe`

Java fallback mode:

- `run-circuitjs-offline.bat`

The native app now includes a built-in circuit library sidebar (with filter and
collapse toggle) to mirror the web-shell style workflow without running a local server.

This launches the local Java simulator from `src/circuit.jar` as a standalone
desktop app. No internet is required after the jar is built.

Need a consolidated native package (no browser dependency)?

- `powershell -NoProfile -ExecutionPolicy Bypass -File .\build-circuitjs-native.ps1`

This uses `jpackage` to create a native Windows app bundle from `src/circuit.jar`.
For a single installer executable artifact, use:

- `powershell -NoProfile -ExecutionPolicy Bypass -File .\build-circuitjs-native.ps1 -Installer`

To produce a portable zip from the native app folder:

- `powershell -NoProfile -ExecutionPolicy Bypass -File .\package-circuitjs-native-portable.ps1`

To create a shareable offline package (zip) containing the launcher and jar:

- `package-circuitjs-offline.bat`

Web offline package (Falstad-equivalent)
---------------------------------------

For a portable offline web copy of the CircuitJS application, use this build script:

- `powershell -ExecutionPolicy Bypass -File .\build-circuitjs-offline-web.ps1`

What it does:

- clones/updates `circuitjs1-source` (upstream web implementation)
- runs the web build steps (`compileGwt` + `makeSite`)
- packages the generated `site` output into `dist/circuitjs-offline-web-<timestamp>.zip`
- includes `run-circuitjs-offline-web.ps1` for launching directly from disk

Prerequisites for this step:

- `git` in `PATH`
- Java 8+ JDK

If `gradle` is not yet available globally, use:

- `powershell -NoProfile -ExecutionPolicy Bypass -File .\ensure-gradle.ps1 -Version 8.7`

That command returns the path to a local Gradle executable you can use below:

If you already have `gradlew.bat` in `circuitjs1-source`, the script can use it automatically.

Example with a custom Gradle command (from `ensure-gradle.ps1`):

- `$gradle = & .\ensure-gradle.ps1 -Version 8.7`
- `powershell -NoProfile -ExecutionPolicy Bypass -File .\build-circuitjs-offline-web.ps1 -GradleCommand $gradle`

After unpacking, launch the offline web package with:

- `powershell -NoProfile -ExecutionPolicy Bypass -File .\run-circuitjs-offline-web.ps1`
- `powershell -NoProfile -ExecutionPolicy Bypass -File .\run-circuitjs-offline-web.ps1 -Simple`

Quick smoke check:

- `powershell -NoProfile -ExecutionPolicy Bypass -File .\test-offline-web-package.ps1`
- `powershell -NoProfile -ExecutionPolicy Bypass -File .\test-offline-web-package.ps1 -Launch -Simple`

`-Launch` keeps the extracted smoke-test workspace on disk so the launched browser
can keep serving files while you verify startup behavior.

Use `-Simple` for a cleaner startup similar to the `hideSidebar=true` mode.

If the circuit list fails to load from the offline package, run with no server first:

- `powershell -NoProfile -ExecutionPolicy Bypass -File .\run-circuitjs-offline-web.ps1 -NoServer`

The package build script now normalizes the offline HTML and manifests to use package-relative paths, so `setuplist.txt` and app assets stay rooted to the extracted folder rather than `//circuit/*`.

If you want to use the circuit simulator as an applet, create an html file and load the applet with:

    <applet code=Circuit.class archive=circuit.jar width=600 height=50>
        Sorry, you need a Java-enabled browser to see the simulation.
        <param name=pause value=20>
    </applet>

If you want to enable import/export of circuit files, you must define two javascript helper functions in the same page:

* `exportCircuit(dump)`, whose first parameter is a string describing the circuit in the same format used for the circuit file.

*  `importCircuit()`, which must return a string describing the circuit in the same format used for the circuit file.

The definition of those functions is up to you (for instance, you may copy the string to/from a textarea).

terms and conditions
--------------------

The terms and conditions for the original code still apply. Check <http://www.falstad.com/licensing.html> before redistributing or modifying the code. You must always consult the original licensing information but, in case the link is unavailable, here is a copy of the original license (as of 2013-05-08):

    You have permission to use these applets in a classroom setting or take
    screenshots as long as the applets are unmodified. Modification or
    redistribution for non-commercial purposes is allowed, as long as you
    credit me (Paul Falstad) and provide a link to my page (the page you
    found the applet(s) on, or http://www.falstad.com/mathphysics.html).

    Contact me for any other uses. The source code for each applet is
    generally available on that applet's web page, but some of the applets
    use third-party source code that has restrictions.

    THIS SOFTWARE IS PROVIDED ``AS IS'' AND WITHOUT ANY EXPRESS OR IMPLIED
    WARRANTIES, INCLUDING, WITHOUT LIMITATION, THE IMPLIED WARRANTIES OF
    MERCHANTIBILITY AND FITNESS FOR A PARTICULAR PURPOSE.

Rodrigo Hausen's changes are in the public domain (but it would be nice if you credited me alongside Paul if you use this version).

