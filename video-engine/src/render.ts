import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";

import { RenderManifestSchema, type RenderManifest } from "./types/manifest";

function parseArgs(argv: string[]): Record<string, string> {
  const args: Record<string, string> = {};
  for (let i = 0; i < argv.length; i += 1) {
    const key = argv[i];
    if (key.startsWith("--") && i + 1 < argv.length) {
      args[key.slice(2)] = argv[i + 1];
      i += 1;
    }
  }
  return args;
}

function emitProgress(percent: number, stage: string): void {
  process.stdout.write(JSON.stringify({ type: "progress", percent, stage }) + "\n");
}

function detectMimeType(filePath: string): string {
  const ext = path.extname(filePath).toLowerCase();
  if (ext === ".mov") return "video/quicktime";
  if (ext === ".webm") return "video/webm";
  return "video/mp4";
}

function startLocalMediaServer(filePath: string): Promise<{ url: string; close: () => void }> {
  const stat = fs.statSync(filePath);
  const contentType = detectMimeType(filePath);

  const server = http.createServer((req, res) => {
    const range = req.headers.range;
    if (range) {
      const match = /bytes=(\d+)-(\d*)/.exec(range);
      const start = match ? Number(match[1]) : 0;
      const end = match && match[2] ? Math.min(Number(match[2]), stat.size - 1) : stat.size - 1;
      res.writeHead(206, {
        "Content-Range": `bytes ${start}-${end}/${stat.size}`,
        "Accept-Ranges": "bytes",
        "Content-Length": end - start + 1,
        "Content-Type": contentType,
      });
      fs.createReadStream(filePath, { start, end }).pipe(res);
      return;
    }
    res.writeHead(200, {
      "Content-Length": stat.size,
      "Content-Type": contentType,
      "Accept-Ranges": "bytes",
    });
    fs.createReadStream(filePath).pipe(res);
  });

  return new Promise((resolve, reject) => {
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const addr = server.address();
      if (!addr || typeof addr === "string") {
        reject(new Error("Could not bind local media server."));
        return;
      }
      resolve({
        url: `http://127.0.0.1:${addr.port}/source${path.extname(filePath) || ".mp4"}`,
        close: () => server.close(),
      });
    });
  });
}

async function main(): Promise<void> {
  const args = parseArgs(process.argv.slice(2));
  const manifestPath = args["manifest"];
  const outputPath = args["output"];
  const browserExecutable = args["browser-executable"] || process.env.REMOTION_BROWSER_EXECUTABLE;
  const bundleDirArg = args["bundle-dir"];

  if (!manifestPath || !outputPath) {
    throw new Error("Usage: tsx src/render.ts --manifest <manifest.json> --output <output.mp4>");
  }

  const rawText = fs.readFileSync(manifestPath, "utf-8");
  const parsed: RenderManifest = RenderManifestSchema.parse(JSON.parse(rawText));

  // Resolve local source file path over ephemeral HTTP Range server when needed
  let mediaServer: { url: string; close: () => void } | null = null;
  try {
    const rawVideoSrc = parsed.sourceDemo.videoSrc;
    if (!rawVideoSrc) {
      throw new Error("sourceDemo.videoSrc must be provided to render.");
    }
    if (!rawVideoSrc.startsWith("http://") && !rawVideoSrc.startsWith("https://")) {
      const resolvedFile = path.resolve(rawVideoSrc);
      if (!fs.existsSync(resolvedFile)) {
        throw new Error(`Source demo video file does not exist: ${resolvedFile}`);
      }
      mediaServer = await startLocalMediaServer(resolvedFile);
      parsed.sourceDemo.videoSrc = mediaServer.url;
    }

    fs.mkdirSync(path.dirname(path.resolve(outputPath)), { recursive: true });

    let serveUrl: string;
    if (bundleDirArg && fs.existsSync(bundleDirArg)) {
      serveUrl = path.resolve(bundleDirArg);
      emitProgress(15, "Using cached Remotion bundle");
    } else {
      emitProgress(5, "Bundling Remotion composition");
      const entryPoint = path.resolve(__dirname, "entry.ts");
      serveUrl = await bundle({
        entryPoint,
        outDir: bundleDirArg ? path.resolve(bundleDirArg) : undefined,
      });
      emitProgress(20, "Bundle complete");
    }

    const composition = await selectComposition({
      serveUrl,
      id: "ProductAdVariation",
      inputProps: { manifest: parsed },
      browserExecutable: browserExecutable || undefined,
    });

    emitProgress(25, "Rendering frames with Remotion");
    await renderMedia({
      composition,
      serveUrl,
      codec: "h264",
      audioCodec: parsed.sourceDemo.preserveOriginalAudio ? "aac" : undefined,
      pixelFormat: "yuv420p",
      crf: 20,
      outputLocation: path.resolve(outputPath),
      inputProps: { manifest: parsed },
      browserExecutable: browserExecutable || undefined,
      overwrite: true,
      onProgress: ({ progress }) => {
        const mapped = Math.min(95, Math.max(25, Math.round(25 + progress * 70)));
        emitProgress(mapped, "Rendering video frames");
      },
    });

    emitProgress(100, "Render complete");
    process.stdout.write(
      JSON.stringify({
        type: "result",
        outputPath: path.resolve(outputPath),
        width: composition.width,
        height: composition.height,
        fps: composition.fps,
        durationInFrames: composition.durationInFrames,
        durationSeconds: Number((composition.durationInFrames / composition.fps).toFixed(3)),
      }) + "\n"
    );
  } finally {
    mediaServer?.close();
  }
}

main().catch((err: unknown) => {
  const message = err instanceof Error ? err.message : String(err);
  process.stderr.write(JSON.stringify({ type: "error", message }) + "\n");
  process.exit(1);
});
