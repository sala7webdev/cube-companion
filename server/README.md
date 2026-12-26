# Suggestion service (for a Linux VPS)

Needs a domain or subdomain that points to the server, for example `api.example.com`.

    sudo mkdir -p /opt/cube-suggest
    sudo cp suggest.py /opt/cube-suggest/
    sudo cp cube-suggest.service /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable --now cube-suggest

HTTPS with Caddy (add to `/etc/caddy/Caddyfile`, then `sudo systemctl reload caddy`):

    api.example.com {
        reverse_proxy 127.0.0.1:8790
    }

With Nginx, proxy `/suggest` to `http://127.0.0.1:8790` and set `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`.

Then set `ENDPOINT='https://api.example.com/suggest'` in the website page.

Read the suggestions:

    sudo CUBE_DB=/var/lib/cube-suggest/suggestions.db python3 /opt/cube-suggest/suggest.py --list

Daily backup: copy `/var/lib/cube-suggest/suggestions.db` somewhere else, for example from cron.
