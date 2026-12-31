# Hosting

- [Host it publicly](#host-it-publicly)
- [Settings](#settings)
- [Where data is stored](#where-data-is-stored)
- [Update to a new version](#update-to-a-new-version)
- [Update drivers and prices](#update-drivers-and-prices)

## Host it publicly

Do this in the folder with the source code.

1. In `docker-compose.yml`, change the port `"8000:8000"` to `"127.0.0.1:8000:8000"`. Visitors can then come in only through your proxy.
2. Turn on read-only mode. The `.env` file keeps it on after updates:

   ```bash
   echo "READ_ONLY=1" >> .env
   docker compose up -d --build
   ```

3. Wait 10 seconds, then check it:

   ```bash
   curl localhost:8000/api/config
   docker compose ps
   ```

   The first must print `{"read_only":true}`. If it prints `false`, visitors can change your drivers.
   The second must show `127.0.0.1:8000`, not `0.0.0.0:8000`.

4. Put a reverse proxy with HTTPS and rate limits in front.

**With the published image**, this command replaces steps 1 and 2:

```bash
docker run -d --restart unless-stopped -p 127.0.0.1:8000:8000 -e READ_ONLY=1 \
  -v "$PWD/userdata:/srv/userdata" valentas/speaker-designer:latest
```

Check it with `curl` as in step 3, and with `docker ps`.

| Read-only mode blocks | It does not block |
|---|---|
| Adding, importing and deleting drivers | Simulations and exports |
| Uploading and deleting measurements | The 3D check (one at a time, 2 to 4 minutes of CPU) |
| Refreshing all prices | Checking the price of one catalog driver |

> [!WARNING]
> The app itself has no login, no HTTPS and no request limit. Do not skip the port change or the proxy.

Visitors' projects stay in their own browsers. The design is sent to the server for each calculation and is not saved.

## Settings

Set these as environment variables.

| Name | Default | Meaning |
|---|---|---|
| `READ_ONLY` | `0` | `1` blocks changes to drivers, measurements and bulk prices |
| `CUSTOM_DRIVERS_PATH` | `userdata/custom_drivers.json` | Your own drivers |
| `MEASUREMENTS_PATH` | `userdata/measurements` | Uploaded FRD and ZMA files (a folder) |
| `PRICE_CACHE_PATH` | `userdata/price_cache.json` | Prices read from shops |

With Docker Compose, only `READ_ONLY` can be set in `.env`. The paths are written in `docker-compose.yml`: edit that file to change them.

## Where data is stored

Everything the server saves is in `userdata`. In the container this is `/srv/userdata`.

- **Back up:** copy the folder.
- **Move to another server:** copy the folder there before you start.
- **Start clean:** stop the app and rename the folder.

## Update to a new version

**Published image**

```bash
docker pull valentas/speaker-designer:latest
```

Then start it again. To stay on one version, use a dated tag instead of `latest`, for example `2026.12.18.1619`. All versions are on [Docker Hub](https://hub.docker.com/r/valentas/speaker-designer/tags).

**From source**

```bash
git pull
docker compose up -d --build
```

## Update drivers and prices

| You want | Do this |
|---|---|
| First price for a driver without one | **Drivers → Check €** |
| Fresh prices for all priced drivers | **Drivers → Fetch EU prices** |
| New drivers in the catalog | `python3 scripts/sync_drivers.py` |
| New drivers, and fresh prices for the 21 hand-entered ones | `python3 scripts/sync_drivers.py --prices` |

The script changes `app/data/drivers.json`. Rebuild the image afterwards.

Shipping costs and VAT rates are in `app/data/shipping.json`. Nothing updates them: edit the file, and change its `checked` date.
