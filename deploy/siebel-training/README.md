# Siebel training chat → Ph2AI bridge (split-host)

After the training portal moved off the Siebel VM, `siebel_ai_chat.html` still defaulted to `http://127.0.0.1:8088/api/chat`. Browsers on `siebeltraining.shreejientserv.in` therefore called **localhost on the trainee laptop**, not Ph2AI.

## Fix

1. Deploy / restart Ph2AI from this branch so `/siebel/api/chat` accepts **CORS POST** from the training origin and exposes `/siebel/api/greeting` + lab `mode`.
2. Upload `siebel_ai_chat.html` from this folder to the Hostinger site root for `siebeltraining.shreejientserv.in` (replace the existing file). Mirror the same file into the `SiebelTraining` repo (`docs/siebel_ai_chat.html`) when that repo is available.
3. Optional: if you still run `scripts/run_siebel_chat_server.py` on the Siebel host, keep it for local labs only. Production training should use `https://ph2ai.shreejientserv.in/siebel/api/chat`.

## Override without replacing the whole page

```html
<script>
  window.SIEBEL_CHAT_API = 'https://ph2ai.shreejientserv.in/siebel/api/chat';
</script>
```

Place that snippet **before** the main chat script if you cannot overwrite `siebel_ai_chat.html` immediately.
