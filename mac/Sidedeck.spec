# Instructions for PyInstaller, which bundles Python and Sidedeck into one app.
# Run mac/build.sh instead of using this directly.

analysis = Analysis(
    ["../server/mac_app.py"],
    pathex=["../server"],
    datas=[("../server/config.example.json", "."), ("../phone/dist", "phone")],
    hiddenimports=["uvicorn.lifespan.on", "uvicorn.loops.auto", "uvicorn.protocols.http.auto",
                   "uvicorn.protocols.websockets.auto"],
    excludes=["pytest", "tkinter"],
)
executable = EXE(PYZ(analysis.pure), analysis.scripts, exclude_binaries=True, name="Sidedeck", console=False)
files = COLLECT(executable, analysis.binaries, analysis.datas, name="Sidedeck")
BUNDLE(
    files,
    name="Sidedeck.app",
    icon="Sidedeck.icns",
    bundle_identifier="io.github.ryu915.sidedeck",
    info_plist={
        "CFBundleShortVersionString": "0.1.0",
        "LSUIElement": True,  # lives in the menu bar, not the Dock
        "NSHighResolutionCapable": True,
        # macOS shows these sentences when it asks for permission.
        "NSAppleEventsUsageDescription": "Sidedeck controls Spotify and other apps when you tap a button on your phone.",
        "NSLocalNetworkUsageDescription": "Sidedeck talks to your phone over your Wi-Fi.",
        # Allows the plain HTTP settings page, but only from this Mac or its local network.
        "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True},
    },
)
