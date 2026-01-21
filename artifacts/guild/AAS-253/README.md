# AAS-253: Implement Graceful Shutdown

- Added IPC server shutdown handling on task cancellation to avoid grpc shutdown warnings.
- Ensured hub shutdown cancels IPC task and signals the web server to exit.
- Verified shutdown no longer emits gRPC event loop warnings in short-run tests.

## Files
- core/ipc_server.py
- hub.py
