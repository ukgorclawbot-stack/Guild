# Game Automation Functions

This document lists function-level capabilities exposed by the `game_automation` plugin.

## IPC discovery
Use the IPC command to list functions:

```
game.function.list
```

## Functions
- `game.input.send_key`
  - Args: `key` (string), `duration` (float)
  - Description: Send a keypress to the game client.
- `game.view.get_position`
  - Args: none
  - Description: Get the current player position.
- `game.interaction.move_to`
  - Args: `x` (float), `y` (float), `z` (float?)
  - Description: Move to a coordinate.
- `game.interaction.follow_route`
  - Args: `route_name` (string), `forward` (bool)
  - Description: Follow a named route.
- `game.trainer.start`
  - Args: `name` (string), `difficulty` (string)
  - Description: Start a trainer.
- `game.trainer.stop`
  - Args: `name` (string)
  - Description: Stop a trainer.
- `game.trainer.status`
  - Args: `name` (string?)
  - Description: Get trainer status.
