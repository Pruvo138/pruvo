// Worker'in ftsSorgu'sunu argv[2]'deki JSON listesi icin basar (tools/parca-dizini-test.py kiyaslar).
import { ftsSorgu, limitOku } from "../src/index.js";

const girdiler = JSON.parse(process.argv[2] || "[]");
const limitler = JSON.parse(process.argv[3] || "[]");
process.stdout.write(JSON.stringify({
  sorgu: girdiler.map((q) => ftsSorgu(q)),
  limit: limitler.map((l) => limitOku(l)),
}));
