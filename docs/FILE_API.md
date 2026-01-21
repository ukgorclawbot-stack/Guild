# File API

The file API provides read/write access to allowed filesystem roots.

Configure roots with `FILE_ACCESS_ROOTS`, for example:

```
FILE_ACCESS_ROOTS='["D:\\\\"]'
```

Additional limits:
- `FILE_ACCESS_ALLOW_HIDDEN` blocks dotfiles by default.
- `FILE_ACCESS_MAX_BYTES` limits read responses.

## Endpoints

All endpoints require `files:read` or `files:write` scopes.

```
GET  /files/list?path=.
GET  /files/read?path=path/to/file.txt
GET  /files/read?path=path/to/file.bin&mode=base64
POST /files/write
POST /files/mkdir
POST /files/delete
```

## Request bodies

Write:

```
{
  "path": "notes.txt",
  "content": "hello",
  "mode": "text",
  "overwrite": true,
  "create_parents": true
}
```

Delete:

```
{
  "path": "notes.txt"
}
```
