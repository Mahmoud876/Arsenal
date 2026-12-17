import { useState } from "react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface PhotoInputProps {
  id: string;
  label: string;
  onChange: (file: File | null) => void;
  required?: boolean;
}

/** File picker for a face photo, with a round preview. */
export function PhotoInput({ id, label, onChange, required = false }: PhotoInputProps) {
  const [preview, setPreview] = useState<string | null>(null);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] ?? null;
    onChange(file);
    if (!file) {
      setPreview(null);
      return;
    }
    const reader = new FileReader();
    reader.onloadend = () => setPreview(reader.result as string);
    reader.readAsDataURL(file);
  };

  return (
    <div>
      <Label htmlFor={id}>{label}</Label>
      <Input id={id} type="file" accept="image/*" onChange={handleChange} required={required} />
      <p className="text-xs text-muted-foreground mt-1">
        A clear, front-facing photo. The kiosk recognises the user from it.
      </p>
      {preview && (
        <img src={preview} alt="Preview" className="mt-2 h-24 w-24 rounded-full object-cover border-2 border-border" />
      )}
    </div>
  );
}
