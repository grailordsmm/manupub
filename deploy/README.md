# Install on a CloudPanel server

For Ubuntu or Debian with Redis 7 or newer. Not yet run on a real server.

1. In CloudPanel choose **Add Site**, then **Create a Reverse Proxy**, for `manupub.com` with the proxy URL `http://127.0.0.1:8000`.
2. On the site's **SSL/TLS** tab create a Let's Encrypt certificate.
3. On the **Security** tab allow traffic from Cloudflare only. Visitor limits depend on this.
4. On the **Vhost** tab set `client_max_body_size 51m;` inside the `server` block and add `access_log off;`. Check that the proxy passes `proxy_set_header Host $host;`.
5. Connect to the server as root, for example with `ssh root@SERVER`, then run:

```bash
git clone https://github.com/grailordsmm/manupub.git /opt/manupub/app
bash /opt/manupub/app/deploy/install.sh
```

6. Copy the site key and secret of the Manupub widget from Cloudflare, under **Turnstile**, into the settings file:

```bash
nano /etc/manupub/api.env
```

7. Run the install script again. It starts the services.

```bash
bash /opt/manupub/app/deploy/install.sh
```

8. Check that the server answers `{"ready":true}`:

```bash
curl http://127.0.0.1:8000/health/ready
```

## Update

```bash
git -C /opt/manupub/app pull && bash /opt/manupub/app/deploy/install.sh
```

## If something fails

- See why a service stopped with `journalctl -u manupub-worker@heavy -n 50`. Use `manupub-api` or `manupub-worker@standard` for the others.
- If PDF is missing from the upload box, the heavy worker is not running.
- "Invalid gateway" means the proxy sent another host name, or the request did not come through Cloudflare.
