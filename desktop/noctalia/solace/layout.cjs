const fs = require("node:fs");
const path = require("node:path");
const user = require("node:os").userInfo().username;
const uri = (file, type) => "data:image/" + type + ";base64," + fs.readFileSync(file).toString("base64");
const logo = fs.readFileSync("/usr/share/pixmaps/astral.svg", "utf8").match(/<svg[^>]*>([\s\S]*)<\/svg>/)[1];
const layout = fs.readFileSync(path.join(__dirname, "frame-lock.svg"), "utf8")
  .replace("{{ruins}}", uri("/usr/local/bin/astral-frame/assets/wallpaper-ruins.jpg", "jpeg"))
  .replace("{{logo}}", logo)
  .replace("{{avatar}}", uri("/var/lib/AccountsService/icons/" + user, "png"))
  .replace("{{user}}", user.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;"));
fs.writeFileSync(process.argv[2], layout, { mode: 0o600 });
