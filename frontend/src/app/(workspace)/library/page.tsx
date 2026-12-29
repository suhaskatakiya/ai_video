import { Film, Upload } from "lucide-react";

import { EmptyState } from "@/components/layout/EmptyState";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

const ASPECT_FORMATS = ["9:16 Reels / TikTok", "4:5 Portrait Feed", "1:1 Square", "16:9 Landscape"];

export default function VideoLibraryPage() {
  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title="Video Library"
        badge="Phase 3 & 6"
        description="Store immutable original product demonstration footage alongside captioned MP4 ad variations exported via Remotion and FFmpeg."
        actions={
          <Button disabled>
            <Upload className="h-4 w-4" />
            Upload demo footage (Phase 3)
          </Button>
        }
      />

      <Card className="bg-secondary/35">
        <CardContent className="flex flex-wrap items-center justify-between gap-3 py-4">
          <span className="text-sm font-medium text-foreground">Planned export aspect ratios</span>
          <div className="flex flex-wrap gap-2">
            {ASPECT_FORMATS.map((fmt) => (
              <Badge key={fmt} variant="outline" className="bg-card font-mono text-[11px]">
                {fmt}
              </Badge>
            ))}
          </div>
        </CardContent>
      </Card>

      <EmptyState
        icon={Film}
        plannedPhase="Phase 3 (Uploads) · Phase 6 (Exports)"
        title="Your media library is empty"
        description="Direct-to-S3 uploads for original product demonstration videos unlock in Phase 3. Rendered, captioned MP4 variations (12/month on Brand Starter) will appear here once Remotion and FFmpeg workers launch in Phase 6."
        note="S3-compatible object storage credentials and FFmpeg binaries are not connected in Phase 1."
      />
    </div>
  );
}
