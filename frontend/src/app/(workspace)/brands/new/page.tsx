"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";

import { useAuth } from "@/components/auth/AuthProvider";
import { BrandForm } from "@/components/brands/BrandForm";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { brandsApi, type BrandWritePayload } from "@/lib/brands";

export default function NewBrandPage() {
  const router = useRouter();
  const { activeWorkspace } = useAuth();
  const canManage = activeWorkspace?.role === "OWNER" || activeWorkspace?.role === "ADMIN";

  async function handleCreate(payload: BrandWritePayload) {
    if (!activeWorkspace) return;
    const created = await brandsApi.create(activeWorkspace.id, payload);
    router.push(`/brands/${created.id}`);
  }

  return (
    <div className="animate-fade-up space-y-6">
      <Button variant="ghost" size="sm" asChild>
        <Link href="/brands">
          <ArrowLeft className="h-4 w-4" />
          Back to brands
        </Link>
      </Button>

      <PageHeader
        title="Create Brand"
        badge={activeWorkspace?.plan}
        description="Define your brand identity, visual tokens, tone of voice, and prohibited claim guardrails."
      />

      <Card>
        <CardHeader>
          <CardTitle>Brand Profile</CardTitle>
          <CardDescription>
            {canManage
              ? "Prohibited claims defined here cannot be added as approved product claims."
              : "Only workspace OWNER or ADMIN members can create brands."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <BrandForm
            submitLabel="Create brand"
            disabled={!canManage}
            onSubmit={handleCreate}
          />
        </CardContent>
      </Card>
    </div>
  );
}
