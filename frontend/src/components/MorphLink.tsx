import { Link, type LinkProps, useNavigate } from "react-router-dom";
import { morph } from "../lib/morph";

/** Un lien dont le bloc `grow` (un parent du lien) grandit jusqu'à l'élément `into` de la page suivante. */
export function MorphLink({ grow, into, ...props }: LinkProps & { grow: string; into: string }) {
  const navigate = useNavigate();
  return (
    <Link
      {...props}
      onClick={(e) => {
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return; // nouvel onglet : le navigateur s'en charge
        e.preventDefault();
        morph(e.currentTarget.closest<HTMLElement>(grow), () => navigate(props.to, { state: props.state }), into);
      }}
    />
  );
}
