import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Pencil } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import { PhotoInput } from "./PhotoInput";
import type { User } from "@/types/inventory";

export function EditUserDialog({ user }: { user: User }) {
  const [open, setOpen] = useState(false);
  const [fullName, setFullName] = useState(user.full_name ?? '');
  const [imageFile, setImageFile] = useState<File | null>(null);
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const mutation = useMutation({
    mutationFn: async () => {
      const name = fullName.trim();
      const nameChanged = name !== (user.full_name ?? '');
      if (imageFile) {
        await api.uploadUserImage(user.id, imageFile, nameChanged ? name || null : undefined);
      } else if (nameChanged) {
        await api.updateUser(user.id, { full_name: name || null });
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['users'] });
      toast({ title: "User updated" });
      setOpen(false);
      setImageFile(null);
    },
    onError: (error: Error) => {
      queryClient.invalidateQueries({ queryKey: ['users'] });
      toast({ title: "Error", description: error.message, variant: "destructive" });
    },
  });

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        setOpen(o);
        if (o) { setFullName(user.full_name ?? ''); setImageFile(null); }
      }}
    >
      <DialogTrigger asChild>
        <Button variant="ghost" size="icon" aria-label={`Edit ${user.username}`} title="Edit">
          <Pencil className="h-4 w-4 text-muted-foreground" />
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Edit {user.username}</DialogTitle>
        </DialogHeader>
        <form onSubmit={(e) => { e.preventDefault(); mutation.mutate(); }} className="space-y-4">
          <div>
            <Label htmlFor={`edit-name-${user.id}`}>Full Name</Label>
            <Input id={`edit-name-${user.id}`} value={fullName} onChange={(e) => setFullName(e.target.value)} />
          </div>
          <PhotoInput
            id={`edit-photo-${user.id}`}
            label={user.has_face ? "Replace face photo (optional)" : "Face photo (needed for the kiosk)"}
            onChange={setImageFile}
          />
          <Button type="submit" className="w-full" disabled={mutation.isPending}>
            {mutation.isPending ? 'Saving...' : 'Save'}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
