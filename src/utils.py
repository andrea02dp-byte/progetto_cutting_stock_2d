import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.widgets import Slider
from matplotlib.backends.backend_pdf import PdfPages
from datetime import datetime
import random
import os


# =========================================================
# PREPROCESSING
# =========================================================
def preprocess_data(plates, pieces):
    """
    Pulizia e ordinamento dati.
    """

    valid_plates = [p for p in plates if p.quantity > 0 and p.w > 0 and p.h > 0]

    if not valid_plates:
        raise ValueError("Nessuna lastra valida disponibile!")

    max_w = max(p.w for p in valid_plates)
    max_h = max(p.h for p in valid_plates)

    valid_pieces = [
        p for p in pieces
        if p.demand > 0 and (
            (p.w <= max_w and p.h <= max_h) or
            (p.h <= max_w and p.w <= max_h)
        )
    ]

    valid_pieces.sort(key=lambda x: x.w * x.h, reverse=True)
    valid_plates.sort(key=lambda x: x.w * x.h, reverse=True)

    return valid_plates, valid_pieces

# =========================================================
# CALCOLA ORE E MINUTI
# =========================================================

def seconds_to_hours_minutes(seconds):
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    return hours, minutes


# =========================================================
# ANALISI SOLUZIONE
# =========================================================
def compute_solution_audit(plates, pieces, patterns, solution_values):

    used_patterns = {p_idx: qty for p_idx, qty in solution_values.items() if qty > 1e-6}

    used_piece_counts = {p.id: 0 for p in pieces}

    for p_idx, qty in used_patterns.items():
        pattern = patterns[p_idx]
        for piece_id, count in pattern.pieces.items():
            used_piece_counts[piece_id] += count * qty

    unsatisfied = []
    unused_pieces = []

    for p in pieces:
        used = used_piece_counts.get(p.id, 0)
        if used < p.demand:
            unsatisfied.append((p.id, p.demand, used))
        if used == 0:
            unused_pieces.append(p.id)

    used_plate_ids = {patterns[p_idx].plate_id for p_idx in used_patterns}
    unused_plates = [pl.id for pl in plates if pl.id not in used_plate_ids]

    return used_patterns, used_piece_counts, unsatisfied, unused_pieces, unused_plates


# =========================================================
# PDF REPORT
# =========================================================
def export_solution_to_pdf(plates, pieces, patterns, solution_values, hours, minutes, total_seconds):

    used_patterns, used_piece_counts, unsatisfied, unused_pieces, unused_plates = compute_solution_audit(
        plates, pieces, patterns, solution_values
    )

    if not used_patterns:
        return
    
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"Report_Produzione_{timestamp}.pdf"

    random.seed(42)
    colors = {p.id: "#%06x" % random.randint(0, 0xFFFFFF) for p in pieces}

    with PdfPages(filename) as pdf:

        # =====================================================
        # PAGINA OVERVIEW
        # =====================================================
        fig_info = plt.figure(figsize=(8.27, 11.69))
        plt.axis('off')

        area_pezzi = 0
        area_lastre = 0

        for p_idx, qty in used_patterns.items():
            pattern = patterns[p_idx]
            plate = next(pl for pl in plates if pl.id == pattern.plate_id)
            area_lastre += plate.w * plate.h * qty

            for piece_id, count in pattern.pieces.items():
                piece = next(p for p in pieces if p.id == piece_id)
                area_pezzi += piece.w * piece.h * count * qty

        yield_val = (area_pezzi / area_lastre * 100) if area_lastre > 0 else 0

        header = (
            f"REPORT TECNICO DI TAGLIO\n"
            f"{'='*50}\n"
            f"Data: {datetime.now().strftime('%d/%m/%Y %H:%M')}\n\n"
            f"Tempo di calcolo: {hours}h {minutes}m {total_seconds % 60}s\n\n"
            f"RIASSUNTO:\n"
            f" - Lastre utilizzate: {sum(used_patterns.values()):.0f}\n"
            f" - Resa: {yield_val:.2f}%\n"
            f" - Waste: {100 - yield_val:.2f}%\n\n"
        )

        header += "MAGAZZINO:\n"
        for pl in plates:
            header += f" - Lastra {pl.id}: {pl.w}x{pl.h} (Disp: {pl.quantity})\n"

        header += "\nDOMANDA:\n"
        for pc in pieces:
            header += f" - Pezzo {pc.id}: {pc.w}x{pc.h} (Domanda: {pc.demand})\n"

        header += "\nGAPS:\n"

        header += "\n- NON SODDISFATTI:\n"
        if not unsatisfied:
            header += "  ✔ OK\n"
        else:
            for pid, d, u in unsatisfied:
                header += f"  - P{pid}: {u}/{d}\n"

        header += "\n- NON USATI:\n"
        header += f"  {unused_pieces if unused_pieces else '✔ Nessuno'}\n"

        header += "\n- LASTRE NON USATE:\n"
        header += f"  {unused_plates if unused_plates else '✔ Nessuna'}\n"

        plt.text(0.03, 0.95, header, fontsize=9, family='monospace', va='top')
        pdf.savefig(fig_info)
        plt.close()

        # =====================================================
        # PATTERN PAGES
        # =====================================================
        for p_idx, qty in used_patterns.items():

            fig, ax = plt.subplots(figsize=(8.27, 11.69))
            pattern = patterns[p_idx]
            plate = next(pl for pl in plates if pl.id == pattern.plate_id)

            ax.set_title(
                f"PATTERN #{p_idx} | Lastra {plate.id} ({plate.w}x{plate.h}) | Qta {int(qty)}",
                fontsize=12
            )

            ax.add_patch(
                patches.Rectangle(
                    (0, 0), plate.w, plate.h,
                    linewidth=2, edgecolor='black', facecolor='#f4f4f4'
                )
            )

            curr_x, curr_y, row_h = 0, 0, 0

            for piece_id, p_qty in pattern.pieces.items():
                piece = next(p for p in pieces if p.id == piece_id)

                for _ in range(int(p_qty)):

                    if curr_x + piece.w > plate.w:
                        curr_x, curr_y = 0, curr_y + row_h
                        row_h = 0

                    if curr_y + piece.h <= plate.h:

                        # =================================================
                        # RETTANGOLO (SCALA REALE)
                        # =================================================
                        ax.add_patch(
                            patches.Rectangle(
                                (curr_x, curr_y),
                                piece.w,
                                piece.h,
                                facecolor=colors[piece.id],
                                edgecolor='black',
                                linewidth=0.6,
                                alpha=0.85
                            )
                        )

                        # =================================================
                        # ETICHETTA SEMPRE VISIBILE
                        # =================================================
                        font_size = max(6, min(10, piece.w * piece.h / 20000))

                        ax.text(
                            curr_x + piece.w / 2,
                            curr_y + piece.h / 2,
                            f"P{piece.id}\n{piece.w}x{piece.h}",
                            ha='center',
                            va='center',
                            fontsize=font_size,
                            color='black',
                            weight='bold',
                            bbox=dict(
                                facecolor='white',
                                alpha=0.7,
                                edgecolor='none',
                                boxstyle='round,pad=0.2'
                            )
                        )

                        row_h = max(row_h, piece.h)
                        curr_x += piece.w

            ax.set_xlim(0, plate.w)
            ax.set_ylim(0, plate.h)
            ax.set_aspect('equal')
            ax.axis('off')

            pdf.savefig(fig)
            plt.close()

    print(f"📄 PDF salvato: {os.path.abspath(filename)}")

    # =====================================================
    # CONSOLE REPORT
    # =====================================================
    print("\n" + "=" * 60)
    print("📊 ANALISI FINALE SOLUZIONE")
    print("=" * 60)

    if not unsatisfied:
        print("\n✔ Tutti i pezzi soddisfatti")
    else:
        print("\n🔴 NON SODDISFATTI:")
        for pid, d, u in unsatisfied:
            print(f" - P{pid}: {u}/{d}")

    print("\n⚫ NON USATI:")
    print(unused_pieces if unused_pieces else "✔ Nessuno")

    print("\n🟡 LASTRE NON USATE:")
    print(unused_plates if unused_plates else "✔ Nessuna")

    print("\n" + "=" * 60 + "\n")


# =========================================================
# VISUALIZZAZIONE INTERATTIVA
# =========================================================
def plot_solution(plates, pieces, patterns, solution_values):

    used_patterns = {p_idx: qty for p_idx, qty in solution_values.items() if qty > 0}
    if not used_patterns:
        return

    fig, main_ax = plt.subplots(figsize=(12, 9))
    plt.subplots_adjust(left=0.1, bottom=0.15, right=0.85, top=0.95)
    main_ax.axis('off')

    random.seed(42)
    colors = {p.id: "#%06x" % random.randint(0, 0xFFFFFF) for p in pieces}

    all_axes = []
    visible_count = 2
    scroll_max = max(0, len(used_patterns) - visible_count)

    for i, (p_idx, qty) in enumerate(used_patterns.items()):

        ax = fig.add_axes([0.15, 0.1, 0.65, 0.35])
        pattern = patterns[p_idx]
        plate = next(pl for pl in plates if pl.id == pattern.plate_id)

        ax.set_title(
            f"PATTERN #{p_idx} | {plate.w}x{plate.h} | Qta {int(qty)}",
            fontsize=10
        )

        ax.add_patch(
            patches.Rectangle((0, 0), plate.w, plate.h,
                              linewidth=1.5, edgecolor='black',
                              facecolor='#f8f9fa')
        )

        curr_x, curr_y, row_h = 0, 0, 0

        for piece_id, p_qty in pattern.pieces.items():
            piece = next(p for p in pieces if p.id == piece_id)

            for _ in range(int(p_qty)):

                if curr_x + piece.w > plate.w:
                    curr_x, curr_y, row_h = 0, curr_y + row_h, 0

                if curr_y + piece.h <= plate.h:

                    ax.add_patch(
                        patches.Rectangle(
                            (curr_x, curr_y),
                            piece.w,
                            piece.h,
                            facecolor=colors[piece.id],
                            edgecolor='black',
                            linewidth=0.5,
                            alpha=0.9
                        )
                    )

                    # =================================================
                    # ETICHETTA SEMPRE VISIBILE
                    # =================================================
                    font_size = max(6, min(10, piece.w * piece.h / 20000))

                    ax.text(
                        curr_x + piece.w / 2,
                        curr_y + piece.h / 2,
                        f"P{piece.id}\n{piece.w}x{piece.h}",
                        ha='center',
                        va='center',
                        fontsize=font_size,
                        color='black',
                        weight='bold',
                        bbox=dict(
                            facecolor='white',
                            alpha=0.7,
                            edgecolor='none',
                            boxstyle='round,pad=0.2'
                        )
                    )

                    row_h = max(row_h, piece.h)
                    curr_x += piece.w

        ax.set_xlim(0, plate.w)
        ax.set_ylim(0, plate.h)
        ax.set_aspect('equal')
        ax.axis('off')

        all_axes.append(ax)

    ax_slider = plt.axes([0.9, 0.15, 0.02, 0.75])
    slider = Slider(ax_slider, '', 0, scroll_max, valinit=scroll_max, orientation='vertical')

    def update(val):
        pos = slider.val
        for i, ax in enumerate(all_axes):
            relative_idx = i - (scroll_max - pos)
            new_y = 0.15 + (1 - relative_idx) * 0.4
            ax.set_position([0.15, new_y, 0.65, 0.35])
            ax.set_visible(-0.1 <= new_y <= 0.85)

        fig.canvas.draw_idle()

    def on_scroll(event):
        step = 0.5
        if event.button == 'up':
            slider.set_val(min(slider.val + step, scroll_max))
        elif event.button == 'down':
            slider.set_val(max(slider.val - step, 0))

    slider.on_changed(update)
    fig.canvas.mpl_connect('scroll_event', on_scroll)

    update(scroll_max)

    print("\n🖥️ Interfaccia Grafica Aperta")
    plt.show()