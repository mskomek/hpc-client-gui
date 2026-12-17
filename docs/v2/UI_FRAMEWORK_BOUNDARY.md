# UI Framework Boundary

The services layer owns state, decisions, and toolkit-neutral view models.
The wx adapter owns production widgets, timers, focus, rendering, and native
dialog execution. Controllers publish data or request objects; adapters decide
how those requests look in the active toolkit.

`EventBus` stores weak callback references, so a destroyed view is not retained
by a controller. Adapters should unsubscribe explicitly when their lifecycle
ends, while dead callbacks are also removed during publication.

The production application and its default test and package workflows use wx.
The former Qt implementation and its tests live under `legacy_qt/` and
`tests_legacy_qt/`; they are preserved for optional compatibility work and are
not part of the production runtime or default release checks.
