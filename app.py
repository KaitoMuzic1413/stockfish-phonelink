import os, sys, time, threading, queue, subprocess, json, logging
if os.name == 'nt':
    import ctypes
    try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception: pass
import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog, messagebox

def app_root():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

ROOT = app_root()
BUNDLE_ROOT = getattr(sys, '_MEIPASS', ROOT)
sys.path.insert(0, os.path.join(ROOT, 'vendor'))
import app_paths
# Writable state (log/profile/session) goes to %APPDATA% in the frozen
# release: the folder holding the .exe may be read-only for the user.
DATA_ROOT = str(app_paths.data_dir())
try:
    import chess, chess.engine, mss
    import numpy as np
    from PIL import Image, ImageTk, ImageStat, ImageChops
    from board_locator import locate_board, inspect_start
    from move_reader import strip_box, read_row, infer_bottom, extend_history
    from phone_capture import phone_window, WindowFrames
    from piece_recognizer import (PieceRecognizer, is_green_board, board_visible,
                                  board_visibility, infer_turn,
                                  last_move_from_highlights, legal_position_from_scores,
                                  beam_position_from_scores, recognition_diagnostics)
except Exception as exc:
    # --noconsole hides tracebacks; leave a log and a dialog instead of
    # the app silently doing nothing when double-clicked.
    import traceback
    detail = traceback.format_exc()
    try:
        with open(os.path.join(DATA_ROOT, 'startup-error.log'), 'a', encoding='utf-8') as f:
            f.write(detail + '\n')
    except OSError:
        pass
    try:
        _root = tk.Tk(); _root.withdraw()
        messagebox.showerror('Stockfish PhoneLink',
            'Ứng dụng không khởi động được: %s\nXem startup-error.log trong %s' % (exc, DATA_ROOT))
        _root.destroy()
    except Exception:
        pass
    raise SystemExit(1)
SCAN_MESSAGES = {
    'phone_missing': 'Không thấy cửa sổ Phone Link. Mở Phone screen trong ứng dụng Phone Link rồi thử lại.',
    'board_missing': 'Không thấy bàn cờ trên Phone screen. Mở khóa điện thoại và đưa bàn cờ lên; nếu vừa bấm Bắt đầu, hãy thử lại sau đó.',
    'board_unreadable': 'Thấy bàn cờ nhưng chưa đọc được thế cờ. Đang thử lại.',
    'board_no_profile': 'Thấy bàn cờ nhưng chưa có mẫu nhận diện phù hợp. Mở bàn ở thế xuất phát '
                        'hoặc bấm “Thêm ảnh mẫu bàn cờ” để nạp ảnh capture ở thế xuất phát.',
    'board_pieces_uncertain': 'Thấy bàn cờ nhưng một số quân chưa khớp đủ chắc để chốt thế cờ. '
                              'Phóng to cửa sổ Phone Link cho bàn rõ hơn, hoặc thêm ảnh mẫu theme ở thế xuất phát.',
    'board_region_off': 'Không căn được khung bàn cờ. Hãy để toàn bộ bàn hiển thị rõ trong Phone Link rồi thử lại.',
    'capture_error': 'Lỗi đọc hình Phone Link. Đang kết nối lại.',
    'board_checking': 'Đang xác nhận vị trí bàn cờ…',
}

def scan_message(problem, detail=None):
    message=SCAN_MESSAGES.get(problem, SCAN_MESSAGES['capture_error'])
    if problem=='capture_error' and detail:
        message+=' Chi tiết: '+str(detail)[:160]
    if problem in ('board_unreadable','board_no_profile',
                   'board_pieces_uncertain','board_region_off','capture_error'):
        message+=' Log: '+os.path.join(DATA_ROOT,'recognition.log')
    return message

def checkmate_turn(board):
    for color in (chess.WHITE,chess.BLACK):
        candidate=board.copy(stack=False); candidate.turn=color
        if candidate.is_checkmate() and candidate.is_valid():return color
    return None

def friendly_error(error, action):
    detail=str(error).strip()
    if detail in SCAN_MESSAGES:
        explanation=SCAN_MESSAGES[detail]
    elif isinstance(error, PermissionError):
        explanation='Windows không cấp quyền truy cập tệp hoặc cửa sổ cần dùng.'
    elif isinstance(error, FileNotFoundError):
        explanation='Không tìm thấy tệp cần thiết. Hãy giải nén đầy đủ thư mục phát hành.'
    elif 'windows-capture' in detail.lower():
        explanation='Thiếu thành phần chụp cửa sổ Phone Link trong bản ứng dụng.'
    elif detail:
        explanation='Chi tiết: '+detail[:240]
    else:
        explanation='Đã xảy ra lỗi không xác định.'
    return (f'{action} không thành công. {explanation}\n'
            f'Nhật ký chi tiết: {os.path.join(DATA_ROOT, "recognition.log")}')

def puzzle_position(placement, side):
    """Build a puzzle position with the selected side to move."""
    board=placement.copy(stack=False)
    board.turn=side
    board.castling_rights=chess.BB_EMPTY
    board.ep_square=None
    board.halfmove_clock=0; board.fullmove_number=1
    return board if board.is_valid() else None

def puzzle_line(board, moves, limit=6):
    """Format the engine's continuation in standard chess notation."""
    position=board.copy(stack=False); san=[]
    for move in moves[:limit]:
        if move not in position.legal_moves:break
        san.append(position.san(move)); position.push(move)
    return 'Tiếp diễn  ' + ' '.join(san) if san else ''
logging.basicConfig(filename=os.path.join(DATA_ROOT,'recognition.log'),level=logging.INFO,
                    format='%(asctime)s %(levelname)s %(message)s',encoding='utf-8')
PIECE_NAMES = {chess.PAWN:'Tốt', chess.KNIGHT:'Mã', chess.BISHOP:'Tượng',
               chess.ROOK:'Xe', chess.QUEEN:'Hậu', chess.KING:'Vua'}

def move_direction(move, white_bottom=True):
    dx=chess.square_file(move.to_square)-chess.square_file(move.from_square)
    dy=chess.square_rank(move.to_square)-chess.square_rank(move.from_square)
    if not white_bottom:dx,dy=-dx,-dy
    vertical='lên' if dy>0 else 'về' if dy<0 else ''
    horizontal='phải' if dx>0 else 'trái' if dx<0 else ''
    return ' '.join(part for part in (vertical,horizontal) if part) or 'đến'


def describe_move(board, move, white_bottom=True):
    piece = PIECE_NAMES.get(board.piece_type_at(move.from_square), 'Quân')
    start, end = chess.square_name(move.from_square), chess.square_name(move.to_square)
    action = ' (ăn)' if board.is_capture(move) else ''
    result = f'{piece} {start} {move_direction(move,white_bottom)} {end}{action}'
    if board.is_castling(move): result += ' (nhập thành)'
    if move.promotion: result += f' (phong {PIECE_NAMES[move.promotion]})'
    return result

def describe_line(board, moves, white_bottom=True):
    b = board.copy(); parts = []
    for move in moves:
        parts.append(describe_move(b, move, white_bottom)); b.push(move)
    return '\n'.join(parts)

class App:
    def set_scan_problem(self, problem=None, detail=None):
        message=scan_message(problem,detail) if problem else ''
        changed=getattr(self,'scan_problem_message','')!=message
        self.scan_problem_message=message
        if message:
            if changed:logging.warning('Scan unavailable: %s (%s)',problem,detail or '')
            self.status.configure(text=message)
        elif changed and self.running:
            self.status.configure(text='Đang theo dõi cả hai bên…')

    def __init__(self, root, initial_fen=None, own_black=False):
        self.root=root; root.title('Stockfish • Phone Link')
        root.update_idletasks()
        width,height=1000,680
        screen_w=root.winfo_screenwidth(); screen_h=root.winfo_screenheight()
        x=max(0,(screen_w-width)//2); y=max(0,(screen_h-height)//2)
        root.geometry(f'{width}x{height}+{x}+{y}')
        def report_error(kind,value,trace):
            logging.error('Interface callback failed',exc_info=(kind,value,trace))
            root.deiconify()
            message=friendly_error(value,'Thao tác trong ứng dụng')
            if hasattr(self,'status'):
                self.status.configure(text=message)
            messagebox.showerror('Ứng dụng gặp lỗi',message,parent=root)
        root.report_callback_exception=report_error
        root.minsize(720,500)
        ctk.set_appearance_mode('dark')
        self.bg='#18212b'; self.panel='#222e3a'; self.text='#edf2f7'; self.muted='#acb9c7'; self.accent='#5dd5b0'
        root.configure(fg_color=self.bg)
        self.board=chess.Board(); self.area=None; self.templates={}; self.running=False
        self.white= tk.BooleanVar(value=not own_black); self.orientation=not own_black; self.engine=None; self.events=queue.Queue(); self.busy=False; self.analyzed=None; self.pending=False
        self.auto_color=tk.BooleanVar(value=True); self.color_mode=tk.StringVar(value='auto')
        self.auto_events=queue.Queue(); self.track_events=queue.Queue()
        self.puzzle_active=False
        self.tracking_id=0; self.detecting=False; self.viewer=None; self.screen_bounds=None; self.last_candidate=None
        self.template_orientation=self.orientation
        self.last_moves={chess.WHITE:'—',chess.BLACK:'—'}
        self.mode='visual'; self.move_history=[]; self.strip_area=None
        self.phone_frames=None; self.manual_selection=False
        self.read_failures=0; self.last_ocr=0
        self.piece_reader=None; self.sync_signature=None; self.sync_count=0
        self.animation=None; self.animation_generation=0
        self.suggested_move=None; self.suggestion_fen=None
        self.analysis_id=0
        self.analysis_cancel=None; self.active_analysis=None
        self.refresh_events=queue.Queue(); self.refreshing=False
        self.refresh_metadata_pending=False; self.start_after_scan=True
        self.scan_inflight=None; self.next_scan_at=0; self.refresh_started=0
        self.last_relocate=0
        self.last_phone_check=0
        self.template_fen=chess.STARTING_FEN
        header=ctk.CTkFrame(root,corner_radius=20,fg_color=self.panel)
        header.pack(fill='x',padx=20,pady=(12,8))
        ctk.CTkLabel(header,text='Stockfish',text_color=self.text,
                     font=('Segoe UI',19,'bold'),fg_color='transparent').pack(
                         side='left',padx=(20,0),pady=12)
        ctk.CTkLabel(header,text='  •  Phone Link',text_color=self.text,
                     font=('Segoe UI',11),fg_color='transparent').pack(side='left')
        main=ctk.CTkFrame(root,corner_radius=20,fg_color='transparent')
        main.pack(fill='both',expand=True,padx=20,pady=(0,18))
        main.columnconfigure(0,weight=1); main.rowconfigure(0,weight=1)
        board_panel=ctk.CTkFrame(main,corner_radius=20,fg_color=self.panel)
        board_panel.grid(row=0,column=0,sticky='nsew',padx=(0,16))
        ctk.CTkLabel(board_panel,text='Bàn cờ',text_color=self.text,
                     font=('Segoe UI',11),fg_color='transparent').pack(
                         anchor='w',padx=18,pady=(16,6))
        self.canvas=tk.Canvas(board_panel,background=self.panel,highlightthickness=0,borderwidth=0)
        self.canvas.pack(fill='both',expand=True,padx=10,pady=(0,10))
        self.selected=None; self.square_size=32; self.board_left=22; self.board_top=2
        self.canvas.bind('<Button-1>',self.board_click); self.canvas.bind('<Configure>',lambda e:self.draw())
        sidebar=ctk.CTkScrollableFrame(
            main,width=340,height=600,corner_radius=20,fg_color=self.panel,
            scrollbar_button_color='#344351',
            scrollbar_button_hover_color='#435869')
        sidebar.grid(row=0,column=1,sticky='nsew')
        f=ctk.CTkFrame(sidebar,corner_radius=20,fg_color='transparent')
        f.pack(fill='x',padx=14,pady=14)
        def label(text,style='Panel.TLabel',**kw):
            specs={
                'Section.TLabel':(('Segoe UI',12,'bold'),self.text),
                'Move.TLabel':(('Segoe UI',21,'bold'),self.accent),
                'Muted.TLabel':(('Segoe UI',10),self.muted),
                'Title.TLabel':(('Segoe UI',19,'bold'),self.text),
            }
            font,color=specs.get(style,(('Segoe UI',11),self.text))
            widget=ctk.CTkLabel(
                f,text=text,font=font,text_color=color,fg_color='transparent',
                corner_radius=20,wraplength=300,**kw)
            widget.pack(anchor='w')
            return widget
        label('Màu quân của tôi','Section.TLabel')
        colors=ctk.CTkFrame(f,corner_radius=20,fg_color='transparent')
        colors.pack(anchor='w',pady=(6,12))
        radio_options=(
            ('Trắng','white'),('Đen','black'),('Tự động','auto'))
        for text,value in radio_options:
            ctk.CTkRadioButton(
                colors,text=text,variable=self.color_mode,value=value,
                command=self.change_color_mode,font=('Segoe UI',11),
                text_color=self.text,fg_color=self.accent,
                hover_color='#83e4c6',border_color=self.muted,
                corner_radius=20,width=88).pack(side='left',padx=(0,8))
        ctk.CTkFrame(f,height=1,corner_radius=20,fg_color='#354452').pack(
            fill='x',pady=6)
        label('Nước gợi ý','Section.TLabel')
        self.move=label('—','Move.TLabel'); self.line=label('','Muted.TLabel')
        self.status=label('Mở bàn cờ trên Phone Link rồi bấm Bắt đầu.','Muted.TLabel'); self.status.pack_configure(pady=(6,8))
        self.history_label=label('Trắng  —\nĐen  —','Muted.TLabel')
        ctk.CTkFrame(f,height=1,corner_radius=20,fg_color='#354452').pack(
            fill='x',pady=6)
        label('Theo dõi Phone Link','Section.TLabel')
        label('Ảnh mẫu cần bàn ở thế xuất phát, đủ 32 quân.','Muted.TLabel').pack_configure(pady=(3,6))
        button_style=dict(
            height=40,corner_radius=20,fg_color='#344351',
            hover_color='#435869',text_color=self.text,
            font=('Segoe UI',10))
        self.theme_button=ctk.CTkButton(
            f,text='Thêm ảnh mẫu bàn cờ',command=self.add_theme_sample,
            **button_style)
        self.theme_button.pack(fill='x',pady=3)
        self.start_button=ctk.CTkButton(
            f,text='Bắt đầu',command=self.begin_tracking,height=40,
            corner_radius=20,fg_color=self.accent,hover_color='#83e4c6',
            text_color='#14251f',font=('Segoe UI',11,'bold'))
        self.start_button.pack(fill='x',pady=3)
        self.stop_button=ctk.CTkButton(
            f,text='Dừng',command=self.stop_tracking,state='disabled',
            **button_style)
        self.stop_button.pack(fill='x',pady=3)
        ctk.CTkButton(f,text='Refresh thế cờ',command=self.refresh_position,
                      **button_style).pack(fill='x',pady=3)
        ctk.CTkButton(f,text='Reset bàn cờ',command=self.reset,
                      **button_style).pack(fill='x',pady=3)
        ctk.CTkFrame(f,height=1,corner_radius=20,fg_color='#354452').pack(
            fill='x',pady=9)
        label('Phân tích thủ công','Section.TLabel')
        self.fen=tk.StringVar(value=self.board.fen())
        ctk.CTkEntry(f,textvariable=self.fen,width=280,height=40,
                     corner_radius=20,font=('Segoe UI',10)).pack(fill='x',pady=4)
        ctk.CTkButton(f,text='Phân tích FEN',command=self.manual,
                      **button_style).pack(fill='x',pady=3)
        label('Bấm hai ô trên bàn để sửa nước đi. Dùng khi luật chơi cho phép.','Muted.TLabel').pack_configure(pady=(6,0))
        self.draw()
        candidates=[str(p) for p in app_paths.engine_candidates()]
        self.path=next((p for p in candidates if os.path.exists(p)),candidates[0])
        if os.path.exists(self.path): self.load(self.path)
        else:
            problems=app_paths.startup_problems()
            logging.warning('Startup problems: %s', problems)
            self.status.configure(text='Chưa thấy Stockfish. Chạy Setup.cmd hoặc cài bản đầy đủ có kèm engine.')
        root.after(150,self.poll); root.protocol('WM_DELETE_WINDOW',self.close)
        def center_window():
            try:
                root.update_idletasks()
                w,h=1000,680
                sw,sh=root.winfo_screenwidth(),root.winfo_screenheight()
                root.geometry(f'{w}x{h}+{max(0,(sw-w)//2)}+{max(0,(sh-h)//2)}')
            except Exception: pass
        root.after(120,center_window)
        self.update_tracking_buttons()
        if initial_fen:
            self.fen.set(initial_fen); root.after(300,self.manual)
    def draw(self):
        self.draw_on(self.canvas,primary=True)

    def cancel_move_animation(self):
        self.animation_generation=getattr(self,'animation_generation',0)+1
        self.animation=None

    def animate_moves(self,before,moves):
        if not hasattr(self,'root') or not hasattr(self,'canvas'):
            self.draw()
            return
        current=before.copy(stack=False); steps=[]
        for move in moves:
            if move not in current.legal_moves:
                self.draw()
                return
            start=current.copy(stack=False); piece=start.piece_at(move.from_square)
            if piece is None:
                self.draw()
                return
            motions=[(piece,move.from_square,move.to_square)]
            hidden={move.from_square,move.to_square}
            if (piece.piece_type==chess.PAWN
                    and chess.square_file(move.from_square)!=chess.square_file(move.to_square)
                    and start.piece_at(move.to_square) is None):
                hidden.add(chess.square(chess.square_file(move.to_square),
                                         chess.square_rank(move.from_square)))
            if (piece.piece_type==chess.KING
                    and abs(chess.square_file(move.to_square)
                            -chess.square_file(move.from_square))==2):
                rank=chess.square_rank(move.from_square)
                rook_from=chess.square(7 if move.to_square>move.from_square else 0,rank)
                rook_to=chess.square(5 if move.to_square>move.from_square else 3,rank)
                rook=start.piece_at(rook_from)
                if rook:
                    motions.append((rook,rook_from,rook_to))
                    hidden.update((rook_from,rook_to))
            current.push(move)
            steps.append({'before':start,'after':current.copy(stack=False),
                          'motions':motions,'hidden':hidden})
        if not steps:
            self.draw()
            return
        self.animation_generation=getattr(self,'animation_generation',0)+1
        token=self.animation_generation
        self.animation={'steps':steps,'index':0,'started':time.monotonic(),
                        'duration':.28,'token':token}
        self.draw()
        self.root.after(16,lambda:self.advance_move_animation(token))

    def advance_move_animation(self,token):
        animation=getattr(self,'animation',None)
        if animation is None or animation['token']!=token:return
        now=time.monotonic()
        if now-animation['started']>=animation['duration']:
            animation['index']+=1
            if animation['index']>=len(animation['steps']):
                self.animation=None
                self.draw()
                return
            animation['started']=now
        self.draw()
        self.root.after(16,lambda:self.advance_move_animation(token))

    def draw_on(self,canvas,primary=False):
        canvas.delete('all')
        width,height=canvas.winfo_width(),canvas.winfo_height()
        if width<100 or height<100:return
        size=max(8,int(min(width-56,height-56)/8)); span=size*8
        left=(width-span)//2; top=(height-span)//2
        if primary:self.square_size=size; self.board_left=left; self.board_top=top
        symbols={'K':'♔','Q':'♕','R':'♖','B':'♗','N':'♘','P':'♙','k':'♚','q':'♛','r':'♜','b':'♝','n':'♞','p':'♟'}
        display_board=self.board; animation_step=None; progress=1
        animation=getattr(self,'animation',None) if primary else None
        if animation:
            animation_step=animation['steps'][animation['index']]
            progress=min(1,(time.monotonic()-animation['started'])/animation['duration'])
            if progress<1:display_board=animation_step['before']
            else:display_board=animation_step['after']
        last=display_board.peek() if display_board.move_stack else None
        checked_king=(display_board.king(display_board.turn)
                      if display_board.is_check() else None)
        suggestion=getattr(self,'suggested_move',None)
        if (getattr(self,'suggestion_fen',None)!=self.board.fen()
                or getattr(self,'tracking_paused',False)):
            suggestion=None
        for r in range(8):
            for c in range(8):
                sq=chess.square(c,7-r) if self.orientation else chess.square(7-c,r)
                x,y=left+c*size,top+r*size; color='#e9e4d5' if (r+c)%2==0 else '#598674'
                if last and sq in (last.from_square,last.to_square):color='#b1c77b'
                if sq==self.selected:color='#e7bb58'
                if sq==checked_king:color='#e57373'
                canvas.create_rectangle(x,y,x+size,y+size,fill=color,outline=color)
                p=display_board.piece_at(sq)
                if animation_step and progress<1 and sq in animation_step['hidden']:
                    p=None
                if p:canvas.create_text(x+size/2,y+size/2,text=symbols[p.symbol()],font=('Segoe UI Symbol',-int(size*.76)),fill='#15201d')
                if sq==checked_king:
                    pulse=(time.monotonic()%.9)/.9
                    inset=max(2,round(size*(.06+.14*pulse)))
                    canvas.create_oval(x+inset,y+inset,x+size-inset,y+size-inset,
                                       outline='#c62828',width=max(2,round(size*.055)))
                if suggestion and sq in (suggestion.from_square,suggestion.to_square):
                    target=sq==suggestion.to_square
                    canvas.create_rectangle(x+2,y+2,x+size-2,y+size-2,
                                            outline='#f5bb32' if target else '#48bfe3',
                                            width=max(2,round(size*.055)))
                    if target:
                        d=max(5,round(size*.15))
                        canvas.create_oval(x+4,y+4,x+4+d,y+4+d,fill='#f5bb32',outline='')
        if animation_step and progress<1:
            eased=progress*progress*(3-2*progress)
            for piece,source,target in animation_step['motions']:
                def center(square):
                    file=chess.square_file(square); rank=chess.square_rank(square)
                    col,row=(file,7-rank) if self.orientation else (7-file,rank)
                    return left+(col+.5)*size,top+(row+.5)*size
                sx,sy=center(source); tx,ty=center(target)
                canvas.create_text(sx+(tx-sx)*eased,sy+(ty-sy)*eased,
                                   text=symbols[piece.symbol()],
                                   font=('Segoe UI Symbol',-int(size*.76)),fill='#15201d')
        files='abcdefgh' if self.orientation else 'hgfedcba'
        ranks='87654321' if self.orientation else '12345678'
        coordfont=('Segoe UI',-max(12,min(20,int(size*.27))),'bold')
        for i in range(8):
            x=left+(i+.5)*size; y=top+(i+.5)*size
            for yy in (top-15,top+span+15):canvas.create_text(x,yy,text=files[i],font=coordfont,fill=self.muted)
            for xx in (left-15,left+span+15):canvas.create_text(xx,y,text=ranks[i],font=coordfont,fill=self.muted)
    def change_color_mode(self):
        mode=self.color_mode.get()
        if mode not in ('white','black','auto'):
            return
        self.cancel_move_animation()
        self.auto_color.set(mode=='auto')
        if mode!='auto':
            self.white.set(mode=='white')
        self.tracking_id+=1
        self.stop_tracking(restore=False); self.manual_selection=False
        self.area=None; self.templates={}; self.orientation=self.white.get()
        self.analyzed=None; self.selected=None; self.move.configure(text='—'); self.line.configure(text=''); self.draw()
        choice={'white':'Trắng','black':'Đen','auto':'Tự động'}[mode]
        self.status.configure(text=f'Đã chọn {choice}. Bấm Bắt đầu để đồng bộ lại bàn cờ Phone Link.')
        if self.engine and not self.puzzle_active:self.analyze(self.board.copy())
    def change_side(self):
        self.color_mode.set('white' if self.white.get() else 'black')
        self.change_color_mode()
    def reset(self):
        was_maximized=self.root.state()=='zoomed'
        geometry=self.root.geometry()
        self.cancel_move_animation()
        self.stop_tracking(restore=False); self.manual_selection=False
        self.running=False; self.area=None; self.templates={}; self.board=chess.Board()
        self.orientation=self.white.get(); self.selected=None; self.analyzed=None; self.pending=False
        self.last_moves={chess.WHITE:'—',chess.BLACK:'—'}; self.update_history()
        self.fen.set(self.board.fen()); self.draw(); self.move.configure(text='—'); self.line.configure(text=''); self.update_tracking_buttons()
        if was_maximized:
            self.root.state('zoomed')
        else:
            self.root.geometry(geometry)
        self.status.configure(text='Đã đặt lại bàn trong ứng dụng. Mở bàn cờ trên Phone Link rồi bấm Bắt đầu.')
    def board_click(self,e):
        c,r=(e.x-self.board_left)//self.square_size,(e.y-self.board_top)//self.square_size
        if not (0<=c<8 and 0<=r<8):return
        sq=chess.square(c,7-r) if self.orientation else chess.square(7-c,r)
        if self.selected is None:self.selected=sq
        else:
            m=chess.Move(self.selected,sq)
            if m not in self.board.legal_moves and self.board.piece_type_at(self.selected)==chess.PAWN and chess.square_rank(sq) in (0,7):m=chess.Move(self.selected,sq,promotion=chess.QUEEN)
            if m in self.board.legal_moves:
                self.running=False; self.board.push(m); self.fen.set(self.board.fen()); self.analyzed=None
                self.status.configure(text='Đã sửa nước đi. Bật theo dõi để tiếp tục.')
                if self.engine:self.analyze(self.board.copy())
            self.selected=None
        self.draw()
    def load(self,path):
        try:
            if self.engine: self.engine.quit()
            options={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}
            self.engine=chess.engine.SimpleEngine.popen_uci(path,timeout=10,**options); self.path=path
            self.status.configure(text='Engine đã sẵn sàng')
        except Exception as e:
            self.engine=None
            logging.exception('Could not start Stockfish')
            self.notify_error('Stockfish',e,'Khởi động Stockfish')
    def notify_error(self,title,error,action):
        message=friendly_error(error,action)
        logging.error('%s: %s',action,error)
        if hasattr(self,'status'):
            self.status.configure(text=message)
        messagebox.showerror(title,message,parent=getattr(self,'root',None))
    def report_storage_error(self,action,error):
        message=friendly_error(error,action)
        logging.exception('%s',action)
        if hasattr(self,'status'):
            self.status.configure(text=message)
    def choose(self):
        p=filedialog.askopenfilename(filetypes=[('Executable','*.exe')]);
        if p: self.load(p)
    def capture(self,area=None):
        with mss.mss() as s:
            shot=s.grab(area or s.monitors[0]); return Image.frombytes('RGB',shot.size,shot.rgb)
    def calibrate(self, area, image, bottom=None, force_start=False):
        is_start, detected = inspect_start(image)
        if not is_start and not force_start:return False
        if self.auto_color.get() and detected is not None:
            self.white.set(detected)
        elif bottom is not None and self.auto_color.get():
            self.white.set(bottom)
        elif self.auto_color.get():
            answer=self.ask_color_choice('Màu quân','Quân ở phía dưới bàn cờ là quân nào?')
            if answer is None:return False
            self.white.set(answer)
        self.mode='visual'; self.area=area; self.board=chess.Board(); self.orientation=self.white.get()
        self.template_orientation=self.orientation
        self.template_fen=chess.STARTING_FEN
        self.templates=self.features(image); self.analyzed=None; self.selected=None
        self.last_moves={chess.WHITE:'—',chess.BLACK:'—'}; self.update_history()
        self.fen.set(self.board.fen()); self.draw()
        try:
            image.save(os.path.join(DATA_ROOT,'board_profile.png'))
            self.save_session()
        except OSError as exc:
            logging.exception('Could not save board profile image')
            self.status.configure(text=friendly_error(exc,'Lưu mẫu nhận diện bàn cờ'))
        return True

    def add_theme_sample(self):
        if self.running or self.detecting:
            messagebox.showwarning('Ảnh mẫu bàn cờ',
                                   'Dừng theo dõi trước khi thêm ảnh mẫu.',
                                   parent=self.root)
            return
        path=filedialog.askopenfilename(
            title='Chọn ảnh capture bàn cờ ở thế xuất phát',
            filetypes=[('Ảnh bàn cờ','*.png *.jpg *.jpeg *.bmp *.webp'),
                       ('Tất cả tệp','*.*')],
            parent=self.root)
        if not path:return
        try:
            with Image.open(path) as source:image=source.convert('RGB')
        except OSError as exc:
            self.notify_error('Ảnh mẫu bàn cờ',exc,'Đọc ảnh capture')
            return
        box=locate_board(image)
        if box:
            image=image.crop(box)
        elif image.width!=image.height:
            messagebox.showwarning(
                'Ảnh mẫu bàn cờ',
                'Không tìm thấy bàn cờ. Chọn ảnh capture đã cắt vuông quanh bàn.',
                parent=self.root)
            return
        if image.width<256 or image.height<256:
            messagebox.showwarning(
                'Ảnh mẫu bàn cờ','Ảnh bàn cờ cần có kích thước tối thiểu 256 × 256 px.',
                parent=self.root)
            return
        is_start,orientation=inspect_start(image)
        if not is_start:
            messagebox.showwarning(
                'Ảnh mẫu bàn cờ',
                'Đặt bàn cờ ở thế xuất phát, đủ 32 quân, rồi chụp lại ảnh mẫu.',
                parent=self.root)
            return
        if orientation is None:
            orientation=self.ask_color_choice(
                'Màu quân','Quân Trắng ở phía dưới bàn cờ?')
            if orientation is None:return
        samples=self.features(image,orientation)
        profile_image=os.path.join(DATA_ROOT,'board_profile.png')
        if os.path.exists(profile_image) and not messagebox.askyesno(
                'Thay ảnh mẫu bàn cờ',
                'Ảnh capture mới sẽ thay thế ảnh mẫu theme đang lưu.',
                parent=self.root):
            return
        try:
            image.save(profile_image)
        except OSError as exc:
            logging.exception('Could not save board theme sample')
            self.status.configure(text=friendly_error(exc,'Lưu ảnh mẫu bàn cờ'))
            return
        self.template_orientation=orientation
        self.template_fen=chess.STARTING_FEN
        self.templates=self.remap_templates(samples,chess.Board())
        self._score_cache=None
        self.status.configure(text='Đã thêm ảnh mẫu bàn cờ. Bắt đầu sẽ dùng mẫu này để nhận diện theme.')
        self.save_session()

    def update_history(self):
        self.history_label.configure(text=f"Trắng  {self.last_moves[chess.WHITE]}\nĐen  {self.last_moves[chess.BLACK]}")

    def show_checkmate(self,board=None):
        board=self.board if board is None else board
        if not board.is_checkmate():
            self._checkmate_fen=None
            return False
        fen=board.fen()
        if getattr(self,'_checkmate_fen',None)==fen:return True
        self._checkmate_fen=fen
        winner='Đen' if board.turn==chess.WHITE else 'Trắng'
        self.cancel_analysis()
        self.busy=False; self.pending=False
        self.analyzed=fen
        self.suggested_move=None; self.suggestion_fen=None
        if hasattr(self,'move'):self.move.configure(text='CHIẾU HẾT')
        if hasattr(self,'line'):self.line.configure(text=f'{winner} thắng')
        if hasattr(self,'status'):self.status.configure(text=f'Chiếu hết — {winner} thắng')
        if hasattr(self,'draw'):self.draw()
        logging.info('Checkmate detected: %s wins',winner)
        return True

    def sync_highlighted_move(self,image):
        """Read the last mover from the current board's highlighted squares."""
        last=last_move_from_highlights(self.board,image,self.orientation)
        description=None; color=None
        if last:
            color,move,kind=last
            checked=self.board.copy(stack=False); checked.turn=not color; checked.ep_square=None
            if checked.is_valid():
                if self.board.turn!=checked.turn:
                    self.board=checked; self.analyzed=None
                description=(f'{PIECE_NAMES[kind]} {chess.square_name(move.from_square)} '
                             f'{move_direction(move,self.orientation)} {chess.square_name(move.to_square)}')
                if self.board.move_stack and self.board.peek().from_square==move.from_square and self.board.peek().to_square==move.to_square:
                    before=self.board.copy(); known=before.pop()
                    description=describe_move(before,known,self.orientation)
        if description is None and self.board.move_stack:
            before=self.board.copy(); known=before.pop()
            color=before.turn; description=describe_move(before,known,self.orientation)
        self.last_moves={chess.WHITE:'—',chess.BLACK:'—'}
        if description is not None:self.last_moves[color]=description
        return description is not None

    def checkmate_reader(self):
        if self.piece_reader is None:self.piece_reader=PieceRecognizer()
        return self.piece_reader

    def read_checkmate(self,image,orientation):
        # Phone Link often delivers identical frames between moves.
        key=(image.mode,image.size,orientation,image.tobytes())
        cached=getattr(self,'_checkmate_cache',None)
        if cached is not None and cached[0]==key:
            return cached[1].copy(stack=False) if cached[1] is not None else None
        if not board_visible(image):
            self._checkmate_cache=(key,None)
            return None
        board,margins,scores=self.checkmate_reader().read(image,orientation)
        # An uncertain square often means a notification or animation covers it.
        diag=recognition_diagnostics(scores,margins)
        self._checkmate_diagnostic=diag
        margin=diag['min_margin']; loss=diag['max_loss']
        if margin<.06 or loss>.32:
            reader=self.checkmate_reader()
            logging.warning(
                'Checkmate rejected: size=%sx%s margin=%.3f loss=%.3f '
                'worst_squares=%s references_loaded=%s references_missing=%s',
                image.width,image.height,margin,loss,diag['worst_squares'],
                getattr(reader,'loaded_references',[]),
                getattr(reader,'missing_references',[]))
            self._checkmate_cache=(key,None)
            return None
        self._checkmate_cache=(key,board.copy(stack=False))
        return board

    def read_tracked_checkmate(self,image,orientation,current):
        board=self.read_checkmate(image,orientation)
        if board is not None:return board
        # Same coverage heuristic as the initial scan: do not let one
        # covered square block the legal-position check, whose cost and
        # separation thresholds still guard against a wrong position.
        key=(image.mode,image.size,orientation,image.tobytes(),current.fen())
        cached=getattr(self,'_tracked_cache',None)
        if cached is not None and cached[0]==key:
            return cached[1].copy(stack=False) if cached[1] is not None else None
        scores=self.checkmate_reader().scores(image,orientation)
        board=legal_position_from_scores(scores,current)
        self._tracked_cache=(key,board.copy(stack=False) if board is not None else None)
        return board


    def ask_color_choice(self,title,question):
        """Ask Trắng/Đen with two explicit buttons (never Yes/No).

        Returns True for Trắng, False for Đen, None if cancelled.
        """
        self.root.deiconify()
        result={'value':None}
        dialog=ctk.CTkToplevel(self.root); dialog.title(title)
        dialog.transient(self.root); dialog.resizable(False,False)
        dialog.configure(fg_color=self.bg)
        content=ctk.CTkFrame(dialog,corner_radius=20,fg_color=self.panel)
        content.pack(fill='both',expand=True,padx=10,pady=10)
        ctk.CTkLabel(content,text=question,text_color=self.text,
                     wraplength=360,justify='left').pack(anchor='w',padx=16,pady=(16,12))
        buttons=ctk.CTkFrame(content,corner_radius=20,fg_color='transparent')
        buttons.pack(padx=10,pady=(0,12))
        def choose(value):
            result['value']=value; dialog.destroy()
        for text,value in (('Trắng',True),('Đen',False),('Hủy',None)):
            ctk.CTkButton(
                buttons,text=text,width=92,height=40,corner_radius=20,
                fg_color='#344351',hover_color='#435869',
                text_color=self.text,command=lambda value=value:choose(value)
            ).pack(side='left',padx=5)
        dialog.update_idletasks()
        self.root.update_idletasks()
        width,height=dialog.winfo_reqwidth(),dialog.winfo_reqheight()
        x=(self.root.winfo_screenwidth()-width)//2
        y=(self.root.winfo_screenheight()-height)//2
        dialog.geometry(f'{width}x{height}+{x}+{y}')
        dialog.lift()
        dialog.protocol('WM_DELETE_WINDOW',lambda:choose(None))
        dialog.grab_set(); dialog.focus_force()
        self.root.wait_window(dialog)
        return result['value']

    def ask_turn_choice(self,board):
        """Ask the user whose turn it is when the board is not at the start."""
        while True:
            answer=self.ask_color_choice('Lượt đi','Tới lượt quân nào?')
            if answer is None:return None
            candidate=board.copy(stack=False); candidate.turn=answer
            if candidate.is_valid():return answer
            messagebox.showwarning(
                'Lượt đi không hợp lệ',
                'Lượt đã chọn không hợp lệ với thế cờ hiện tại. Hãy chọn lại.',
                parent=self.root)

    def adopt_checkmate_board(self,area,image,board,orientation,known_turn=False,
                              ask_turn=False):
        if board.board_fen()==chess.STARTING_BOARD_FEN:
            board=chess.Board()
        elif (mate_turn:=checkmate_turn(board)) is not None:
            board.turn=mate_turn
        elif ask_turn:
            answer=self.ask_turn_choice(board)
            if answer is None:return False
            board.turn=answer
            if not board.is_valid():return False
        else:
            turn=infer_turn(board,image,orientation)
            if known_turn and turn is None and board.is_valid():
                pass
            else:
                if turn is None:
                    valid=[]
                    for color in (chess.WHITE,chess.BLACK):
                        board.turn=color
                        if board.is_valid():valid.append(color)
                    if len(valid)==1:turn=valid[0]
                    else:
                        answer=self.ask_turn_choice(board)
                        if answer is None:return False
                        turn=answer
                board.turn=turn
                if not board.is_valid():return False
        self.mode='checkmate'; self.area=area; self.board=board
        self.orientation=orientation; self.analyzed=None; self.selected=None
        self.sync_signature=None; self.sync_count=0
        self.last_moves={chess.WHITE:'—',chess.BLACK:'—'}
        self.sync_highlighted_move(image)
        self.fen.set(self.board.fen()); self.draw(); self.update_history()
        self.show_checkmate()
        logging.info('Checkmate synchronized: %s',self.board.fen())
        return True

    def accept_checkmate(self,area,image):
        if not is_green_board(image) or not board_visible(image):return False
        board=self.read_checkmate(image,True)
        if board is None:return False
        if self.auto_color.get():
            def advance(b):
                return sum((chess.square_rank(s)-3.5)*(1 if p.color else -1)
                           for s,p in b.piece_map().items() if p.piece_type in (chess.PAWN,chess.KING))
            orientation=advance(board)<=0
            self.white.set(orientation)
        else:orientation=self.white.get()
        if not orientation:board=self.read_checkmate(image,False)
        if board is None:return False
        return self.adopt_checkmate_board(area,image,board,orientation,ask_turn=True)

    def green_fallback_starts(self):
        starts=[chess.Board()]
        try:
            with open(os.path.join(DATA_ROOT,'board_profile.json'),encoding='utf-8') as f:
                profile=json.load(f)
            starts.append(chess.Board(profile['fen']))
        except (OSError,ValueError,KeyError) as exc:
            logging.warning('No usable board profile in %s: %s',DATA_ROOT,exc)
        if getattr(self,'board',None) is not None:
            starts.append(self.board.copy(stack=False))
        return starts

    def accept_green_fallback(self,area,image):
        """Recover a green board the strict per-square reader rejected.

        Order: legal beam search from the start/profile/current position
        (covers a game a few moves in, e.g. e4 c5 Nc3 Nc6), then the
        learned-template profile, then start-position calibration.
        """
        self._green_reject_reason='board_pieces_uncertain'
        if not is_green_board(image):
            self._green_reject_reason='board_region_off'
            return False
        # board_visible() is a background-coverage heuristic, not a size
        # check: one covered/mis-cropped square (min coverage <= .20)
        # used to reject the whole 495x495 board before recognition ran,
        # even when every piece was readable.  Log the coverage and let
        # the strict legal beam search below decide; only report
        # board_region_off if nothing can verify the position.
        visibility=board_visibility(image)
        if not visibility['visible']:
            logging.warning(
                'Green fallback: board not fully visible size=%sx%s '
                'green_fraction=%.3f min_coverage=%.3f worst_square=%s; '
                'trying recognition anyway',
                image.width,image.height,visibility['green_fraction'],
                visibility['min_coverage'],visibility['worst_square'])
            # Auto-refine inside the Phone Link crop: the located bounds
            # may include a dark UI strip, shifting every square.  Find
            # the green board again within the crop and shrink to it,
            # adjusting the tracking area by the same offset/scale, so
            # the user is not asked to select the region manually.
            refined=locate_board(image)
            if refined and refined!=(0,0,image.width,image.height):
                rx,ry,rx2,ry2=refined
                if min(rx2-rx,ry2-ry)>=.7*min(image.width,image.height):
                    area={'left':round(area['left']+rx*area['width']/image.width),
                          'top':round(area['top']+ry*area['height']/image.height),
                          'width':round((rx2-rx)*area['width']/image.width),
                          'height':round((ry2-ry)*area['height']/image.height)}
                    image=image.crop(refined)
                    visibility=board_visibility(image)
                    logging.warning(
                        'Green fallback: auto-refined board bounds to %s '
                        'size=%sx%s visible=%s min_coverage=%.3f',
                        refined,image.width,image.height,
                        visibility['visible'],visibility['min_coverage'])
        # Try the selected colour first, then the flipped board: playing
        # black (white on top) with the colour setting still on white
        # otherwise never reaches the correct orientation.  The beam
        # cost/separation checks keep a wrong orientation from matching.
        selected=self.white.get()
        orientations=(True,False) if self.auto_color.get() else (selected,not selected)
        starts=self.green_fallback_starts()
        for orientation in orientations:
            scores=self.checkmate_reader().scores(image,orientation)
            diag=recognition_diagnostics(scores)
            logging.warning(
                'Green fallback beam search orientation=%s size=%sx%s '
                'margin=%.3f loss=%.3f worst_squares=%s',
                orientation,image.width,image.height,
                diag['min_margin'],diag['max_loss'],diag['worst_squares'])
            board=beam_position_from_scores(scores,starts)
            if board is not None:
                self.white.set(orientation)
                logging.info('Green fallback synchronized by beam search: %s',board.fen())
                return self.adopt_checkmate_board(
                    area,image,board,orientation,known_turn=True,ask_turn=True)
        if self.restore_position(area,image,ask_turn=True):
            logging.info('Green fallback synchronized from board profile')
            return True
        if self.calibrate(area,image):
            logging.info('Green fallback synchronized by start calibration')
            return True
        profile=os.path.join(DATA_ROOT,'board_profile.json')
        if not visibility['visible']:
            # Recognition was attempted and still could not verify the
            # position, so the crop really is covered or off-frame.
            self._green_reject_reason='board_region_off'
        elif not os.path.exists(profile):
            self._green_reject_reason='board_no_profile'
        logging.warning('Green fallback exhausted: reason=%s profile=%s log=%s',
                        self._green_reject_reason,profile,
                        os.path.join(DATA_ROOT,'recognition.log'))
        return False


    def read_board_fresh(self,image,preferred_orientation=True):
        """Read the current position from a board crop, either orientation.

        Beam search from the start/profile/current position runs first: it
        knows the turn and rejects a mirrored reading, so a game a few
        moves in (black at the bottom included) syncs exactly.  The strict
        per-square reader covers positions too far from those starts; its
        turn is then inferred from highlights or asked as Trắng/Đen.
        Returns (board, orientation, known_turn) or None.
        """
        orientations=(preferred_orientation,not preferred_orientation)
        starts=self.green_fallback_starts()
        for orientation in orientations:
            scores=self.checkmate_reader().scores(image,orientation)
            board=beam_position_from_scores(scores,starts)
            if board is not None:
                logging.info('Fresh read by beam search orientation=%s: %s',
                             orientation,board.fen())
                return board,orientation,True
        best=None
        for orientation in orientations:
            board=self.read_checkmate(image,orientation)
            if board is None:continue
            diag=getattr(self,'_checkmate_diagnostic',{}) or {}
            quality=(diag.get('max_loss',1),-diag.get('min_margin',0))
            if best is None or quality<best[0]:best=(quality,board,orientation)
        if best is not None:
            logging.info('Fresh read by strict reader orientation=%s: %s',
                         best[2],best[1].fen())
            return best[1],best[2],False
        return None

    def accept_puzzle(self,area,image):
        if not is_green_board(image) or not board_visible(image):return False
        orientation=self.white.get()
        placement=self.read_checkmate(image,orientation)
        board=puzzle_position(placement,orientation) if placement is not None else None
        if board is None:return False
        self.mode='checkmate'; self.area=area; self.board=board
        self.orientation=orientation; self.analyzed=None; self.selected=None
        self.sync_signature=None; self.sync_count=0
        self.last_moves={chess.WHITE:'—',chess.BLACK:'—'}
        self.fen.set(board.fen()); self.draw(); self.update_history()
        logging.info('Puzzle synchronized: %s',board.fen())
        return True

    def apply_checkmate(self,placement,image):
        """Use legal moves when possible; otherwise resync after an obstruction."""
        current=self.board
        if placement.board_fen()==current.board_fen():return
        if getattr(self,'puzzle_active',False):
            # A wrong answer can make the puzzle return to an earlier position.
            previous=current.copy()
            while previous.move_stack:
                previous.pop()
                if previous.board_fen()==placement.board_fen():
                    self.board=previous
                    self.last_moves={chess.WHITE:'—',chess.BLACK:'—'}
                    self.position_analysis_changed(); self.fen.set(previous.fen())
                    self.draw(); self.update_history()
                    return
        path=None; recovered=None; target=placement.board_fen()
        first_moves=list(current.legal_moves)
        probe=current.copy(stack=False)
        # Most scans contain one move. Check those before searching two plies.
        for first in first_moves:
            probe.push(first)
            if probe.board_fen()==target:
                path=[first]; probe.pop()
                recovered=current.copy(); recovered.push(first); break
            probe.pop()
        if recovered is None:
            for first in first_moves:
                probe.push(first)
                for second in list(probe.legal_moves):
                    probe.push(second)
                    if probe.board_fen()==target:
                        path=[first,second]
                        recovered=current.copy(); recovered.push(first); recovered.push(second)
                        probe.pop(); break
                    probe.pop()
                probe.pop()
                if recovered:break
        if recovered:
            b=current.copy()
            for move in path:
                self.last_moves[b.turn]=describe_move(b,move,self.orientation); b.push(move)
            self.board=recovered
        elif getattr(self,'puzzle_active',False):
            # A new puzzle need not be reachable by legal moves from the old one.
            board=puzzle_position(placement,self.white.get())
            if board is None:return
            self.board=board
            self.last_moves={chess.WHITE:'—',chess.BLACK:'—'}
            logging.info('New puzzle synchronized: %s',board.fen())
        else:
            turn=infer_turn(placement,image,self.orientation)
            if turn is None:return
            placement.turn=turn
            if not placement.is_valid():return
            self.board=placement
            self.last_moves={chess.WHITE:'—',chess.BLACK:'—'}
            logging.info('Checkmate resynchronized after interruption')
        self.position_analysis_changed()
        self.fen.set(self.board.fen()); self.update_history()
        if recovered and path:
            self.animate_moves(current,path)
        else:
            self.draw()
        logging.info('Checkmate updated: %s',self.board.fen())
    def save_session(self):
        try:
            with open(os.path.join(DATA_ROOT,'board_profile.json'),'w',encoding='utf-8') as f:
                json.dump({'orientation':self.orientation,'template_orientation':self.template_orientation,
                           'template_fen':self.template_fen,'fen':self.board.fen()},f)
        except OSError as exc:
            self.report_storage_error('Lưu trạng thái bàn cờ',exc)
    def restore_position(self,area,image,ask_turn=False):
        """Resume a board using the piece set learned at the start of a previous game."""
        try:
            with open(os.path.join(DATA_ROOT,'board_profile.json'),encoding='utf-8') as f:profile=json.load(f)
            with Image.open(os.path.join(DATA_ROOT,'board_profile.png')) as saved:
                template_orientation=profile.get('template_orientation',profile['orientation'])
                template_fen=profile.get('template_fen',chess.STARTING_FEN)
                samples=self.features(saved.convert('RGB'),template_orientation)
                templates=self.remap_templates(samples,chess.Board(template_fen))
            previous=chess.Board(profile['fen'])
        except FileNotFoundError:
            return False
        except (OSError,ValueError,KeyError) as exc:
            logging.exception('Could not restore board profile')
            self.report_storage_error('Đọc mẫu bàn cờ đã lưu',exc)
            return False
        choices=[]
        for orientation in (True,False):
            scores=self.square_scores(image,templates,orientation)
            board=chess.Board(None); confident=0
            for sq,values in scores.items():
                ranked=sorted(values.items(),key=lambda item:item[1]); symbol,loss=ranked[0]
                if len(ranked)>1 and ranked[1][1]-loss>=.5:confident+=1
                if symbol!='.':board.set_piece_at(sq,chess.Piece.from_symbol(symbol))
            if confident<56:continue
            valid_turns=[]
            for turn in (chess.WHITE,chess.BLACK):
                board.turn=turn
                if board.is_valid():valid_turns.append(turn)
            if not valid_turns:continue
            wp=list(board.pieces(chess.PAWN,chess.WHITE)); bp=list(board.pieces(chess.PAWN,chess.BLACK))
            progress=(sum(map(chess.square_rank,bp))/len(bp) if bp else 3.5)-(sum(map(chess.square_rank,wp))/len(wp) if wp else 3.5)
            progress+=chess.square_rank(board.king(chess.BLACK))-chess.square_rank(board.king(chess.WHITE))
            choices.append((progress,orientation,board,valid_turns))
        if not choices:return False
        choices.sort(key=lambda x:x[0],reverse=True)
        chosen=choices[0]
        if not self.auto_color.get():
            chosen=next((c for c in choices if c[1]==self.white.get()),None)
            if chosen is None:return False
        elif len(choices)>1 and abs(choices[0][0]-choices[1][0])<2:
            answer=self.ask_color_choice('Màu quân','Quân ở phía dưới bàn cờ là quân nào?')
            if answer is None:return False
            chosen=next((c for c in choices if c[1]==answer),None)
            if chosen is None:return False
        _,orientation,board,turns=chosen
        # Recover the actual turn and castling rights from the last known game when possible.
        recovered=None
        if previous.board_fen()==board.board_fen():recovered=previous
        else:
            for m in previous.legal_moves:
                child=previous.copy(); child.push(m)
                if child.board_fen()==board.board_fen():recovered=child; break
                for m2 in child.legal_moves:
                    grandchild=child.copy(); grandchild.push(m2)
                    if grandchild.board_fen()==board.board_fen():recovered=grandchild; break
                if recovered:break
        if recovered:board=recovered
        if ask_turn and board.board_fen()!=chess.STARTING_BOARD_FEN:
            answer=self.ask_turn_choice(board)
            if answer is None:return False
            board.turn=answer
            if not board.is_valid():return False
        elif not recovered:
            if len(turns)==1:board.turn=turns[0]
            else:
                answer=self.ask_turn_choice(board)
                if answer is None:return False
                board.turn=answer
            messagebox.showinfo('Tiếp tục ván','Đã đọc thế cờ. Quyền nhập thành và bắt tốt qua đường chưa xác định sẽ được bỏ qua.',parent=self.root)
        self.white.set(orientation); self.orientation=orientation; self.area=area
        self.mode='visual'
        self.template_orientation=template_orientation
        self.template_fen=template_fen
        self.templates=templates; self.board=board; self.analyzed=None; self.selected=None
        self.last_moves={chess.WHITE:'—',chess.BLACK:'—'}; self.update_history()
        self.fen.set(board.fen()); self.draw(); self.save_session()
        return True
    def auto_find(self,start_after=True):
        if self.detecting:return
        self.start_after_scan=start_after
        self.detecting=True; self.tracking_id+=1; token=self.tracking_id
        logging.info('Starting board search')
        self.status.configure(text='Đang tìm bàn trong Phone Link…')
        self.root.deiconify()
        self.update_tracking_buttons()
        self.start_button.configure(text='Đang tìm bàn…')
        def capture_and_find():
            def work():
                try:
                    target=phone_window()
                    logging.info('Phone screen found: %s',bool(target))
                    if not target:
                        self.auto_events.put((token,None,None,None,'phone_missing',None,None,None)); return
                    frames=WindowFrames(target); image=frames.frame()
                    if ImageStat.Stat(image).stddev[0]<2:
                        frames.close(); raise RuntimeError('Phone Link đang trả về màn hình trống.')
                    with mss.mss() as s:mon=s.monitors[0].copy()
                    box=locate_board(image)
                    logging.info('Board bounds: %s',box)
                    if box:
                        x,y,x2,y2=box
                        area={'left':target['left']+x,'top':target['top']+y,'width':x2-x,'height':y2-y}
                        sb=strip_box(box)
                        row=read_row(image.crop(sb),debug=True) if not is_green_board(image.crop(box)) and sb[0]>=0 and sb[1]>=0 and sb[2]<=image.width else None
                        logging.info('Move bar: %s',row)
                        sb=(sb[0]+target['left'],sb[1]+target['top'],sb[2]+target['left'],sb[3]+target['top'])
                        self.auto_events.put((token,area,image.crop(box),mon,None,row,sb,frames))
                    else:
                        frames.close(); self.auto_events.put((token,None,None,mon,None,None,None,None))
                except Exception as e:
                    logging.exception('Board search failed')
                    if 'frames' in locals():frames.close()
                    self.auto_events.put((token,None,None,None,str(e),None,None,None))
            threading.Thread(target=work,daemon=True).start()
        self.root.after(100,capture_and_find)
    def accept_move_row(self,area,image,row,strip,ask_turn=False):
        if not row:return False
        history=[]
        if row[0]>1:
            try:
                with open(os.path.join(DATA_ROOT,'move_session.json'),encoding='utf-8') as f:history=json.load(f)
            except (OSError,ValueError) as exc:
                logging.exception('Could not read move history')
                self.report_storage_error('Đọc lịch sử nước đi',exc)
                return False
        history=extend_history(row,history)
        if history is None:return False
        board=chess.Board(); last={chess.WHITE:'—',chess.BLACK:'—'}
        for uci in history:
            move=chess.Move.from_uci(uci)
            if move not in board.legal_moves:return False
            last[board.turn]=describe_move(board,move); board.push(move)
        if ask_turn and board.board_fen()!=chess.STARTING_BOARD_FEN:
            answer=self.ask_turn_choice(board)
            if answer is None:return False
            board.turn=answer
            if not board.is_valid():return False
        if self.auto_color.get():
            bottom=infer_bottom(image)
            if bottom is None:
                bottom=self.ask_color_choice('Màu quân','Quân ở phía dưới bàn cờ là quân nào?')
                if bottom is None:return False
            self.white.set(bottom)
        self.mode='moves'; self.move_history=history; self.board=board; self.area=area
        # Learn the actual pieces from the position just read. The move bar
        # may stop showing the latest move or scroll out of its original crop.
        self.templates=self.remap_templates(self.features(image,self.white.get()),board)
        self.strip_area={'left':strip[0],'top':strip[1],'width':strip[2]-strip[0],'height':strip[3]-strip[1]}
        self.orientation=self.white.get(); self.last_moves=last; self.analyzed=None
        self.fen.set(board.fen()); self.draw(); self.update_history(); self.save_moves()
        # Label a frame from the game with the moves read from its move bar.
        # These samples also allow visual recovery when the move bar is unavailable.
        symbols={p.symbol() for p in board.piece_map().values()}
        if len(symbols)==12:
            self.template_orientation=self.orientation; self.template_fen=board.fen()
            try:
                image.save(os.path.join(DATA_ROOT,'board_profile.png')); self.save_session()
            except OSError as exc:
                self.report_storage_error('Lưu ảnh mẫu bàn cờ',exc)
        return True
    def save_moves(self):
        try:
            with open(os.path.join(DATA_ROOT,'move_session.json'),'w',encoding='utf-8') as f:json.dump(self.move_history,f)
        except OSError as exc:
            self.report_storage_error('Lưu lịch sử nước đi',exc)
    def select(self):
        self.stop_tracking(restore=False); self.root.iconify()
        self.root.after(800,self.select_visible)
    def select_visible(self):
        with mss.mss() as s:
            mon=s.monitors[0].copy(); shot=s.grab(mon); im=Image.frombytes('RGB',shot.size,shot.rgb)
        w=tk.Toplevel(self.root); w.overrideredirect(True); w.geometry(f"{mon['width']}x{mon['height']}+{mon['left']}+{mon['top']}"); w.attributes('-topmost',True)
        c=tk.Canvas(w,width=im.width,height=im.height,cursor='cross'); c.pack(); w.photo=ImageTk.PhotoImage(im); c.create_image(0,0,anchor='nw',image=w.photo)
        c.create_text(20,20,anchor='nw',text='Kéo từ góc trên trái đến góc dưới phải của bàn cờ. Esc để hủy.',fill='red',font=('Segoe UI',15,'bold'))
        start=[]; rect=[]
        def down(e): start[:]=[e.x,e.y]; rect[:]=[c.create_rectangle(e.x,e.y,e.x,e.y,outline='red',width=3)]
        def drag(e):
            if start: c.coords(rect[0],*start,e.x,e.y)
        def up(e):
            if not start:return
            x,y=start; size=min(abs(e.x-x),abs(e.y-y)); x=min(x,e.x); y=min(y,e.y)
            w.destroy(); self.root.deiconify()
            if size<80:return
            area={'left':mon['left']+x,'top':mon['top']+y,'width':size,'height':size}; self.screen_bounds=mon
            crop=im.crop((x,y,x+size,y+size))
            sb=strip_box((x,y,x+size,y+size))
            row=read_row(im.crop(sb)) if sb[0]>=0 and sb[1]>=0 and sb[2]<=im.width else None
            strip=(sb[0]+mon['left'],sb[1]+mon['top'],sb[2]+mon['left'],sb[3]+mon['top'])
            green=is_green_board(crop)
            accepted=(self.accept_checkmate(area,crop)
                      or self.accept_green_fallback(area,crop)) if green else (
                self.accept_move_row(area,crop,row,strip)
                or self.calibrate(area,crop) or self.restore_position(area,crop))
            if accepted:
                self.manual_selection=True
                self.status.configure(text='Đã đọc thế cờ. Bấm bắt đầu theo dõi.')
            elif messagebox.askyesno('Lấy mẫu quân','Bàn đang ở đúng vị trí xuất phát, đủ 32 quân?',parent=self.root):
                if self.calibrate(area,crop,force_start=True):self.status.configure(text='Đã lấy mẫu. Bấm bắt đầu theo dõi.')
            else:
                problem=getattr(self,'_green_reject_reason','board_unreadable') if green else 'board_unreadable'
                self.set_scan_problem(problem)
                messagebox.showwarning('Tìm bàn cờ',self.scan_problem_message,parent=self.root)
        def cancel(e):w.destroy(); self.root.deiconify()
        c.bind('<Button-1>',down); c.bind('<B1-Motion>',drag); c.bind('<ButtonRelease-1>',up); w.bind('<Escape>',cancel); w.focus_force()
    def features(self,im,orientation=None):
        if orientation is None:orientation=self.orientation
        mean=ImageStat.Stat(im.resize((32,32)).convert('RGB')).mean
        green=mean[1]>mean[0]*1.08 and mean[1]>mean[2]*1.12
        out={}; n=im.width/8
        for r in range(8):
            for col in range(8):
                sq=chess.square(col,7-r) if orientation else chess.square(7-col,r)
                tile=im.crop((round(col*n),round(r*n),round((col+1)*n),round((r+1)*n))).resize((32,32)).convert('RGB')
                pix=tile.load(); corners=[pix[x,y] for x,y in [(1,1),(30,1),(1,30),(30,30)]]
                bg=tuple(sorted(p[k] for p in corners)[1] for k in range(3))
                vals=[]
                for p in tile.getdata():
                    if green:
                        red,grn,blue=p; brightness=(red+grn+blue)/3
                        vals.append(0 if grn>red*1.12 and grn>blue*1.12 else brightness-127)
                    else:
                        d=sum(abs(p[k]-bg[k]) for k in range(3))/3
                        vals.append(0 if d<18 else sum(p)/3- sum(bg)/3)
                out[sq]=(tuple(vals), (col+r)%2)
        return out
    def remap_templates(self,samples,board):
        initial=chess.Board(); result={}
        for sq in chess.SQUARES:
            piece=initial.piece_at(sq); symbol=piece.symbol() if piece else '.'
            parity=samples[sq][1]
            matches=[(s,v) for s,v in samples.items()
                     if (board.piece_at(s).symbol() if board.piece_at(s) else '.')==symbol]
            if matches:result[sq]=min(matches,key=lambda item:item[1][1]!=parity)[1]
        return result
    def update_tracking_buttons(self):
        busy=self.running or self.detecting
        self.start_button.configure(text='Bắt đầu',state='disabled' if busy else 'normal')
        self.stop_button.configure(state='normal' if busy else 'disabled')
        if hasattr(self,'theme_button'):
            self.theme_button.configure(state='disabled' if busy else 'normal')

    def begin_tracking(self):
        if self.running or self.detecting:return
        # Bắt đầu always re-reads the current position from the Phone Link
        # window itself (hwnd capture, covered or not) instead of trusting
        # a stale board/region from an earlier scan.
        self.manual_selection=False
        self.auto_find()
    def start_tracking(self):
        self.tracking_id+=1; self.running=True; self.last_candidate=None
        self.set_scan_problem()
        self.update_tracking_buttons()
        self.read_failures=0; self.last_ocr=0
        self.sync_signature=None; self.sync_count=0; self.tracking_paused=False
        self.scan_inflight=None; self.next_scan_at=0
        self.last_relocate=0
        logging.info('Tracking started in %s mode',self.mode)
        self.status.configure(text='Đang theo dõi cả hai bên…')
        self.root.deiconify(); self.place_main_beside_phone()
    def stop_tracking(self,restore=True):
        self.running=False; self.tracking_id+=1; self.last_candidate=None
        self.set_scan_problem()
        self.refreshing=False
        self.scan_inflight=None
        self.detecting=False
        self.refresh_metadata_pending=False
        self.update_tracking_buttons()
        self.tracking_paused=False
        self.suggested_move=None; self.suggestion_fen=None
        self.cancel_analysis()
        self.pending=False
        if self.phone_frames:self.phone_frames.close(); self.phone_frames=None
        if restore:
            self.root.deiconify(); self.status.configure(text='Đã dừng theo dõi')

    def refresh_position(self):
        if self.refreshing:return
        if not self.running:
            self.auto_find(start_after=False); return
        if self.mode!='checkmate':
            self.stop_tracking(restore=False); self.auto_find(); return
        self.refreshing=True; self.tracking_paused=True
        self.refresh_started=time.monotonic()
        self.refresh_metadata_pending=True
        self.cancel_analysis()
        self.suggested_move=None; self.suggestion_fen=None; self.analyzed=None
        self.draw()
        self.tracking_id+=1; token=self.tracking_id
        frames=self.phone_frames; orientation=self.orientation
        def work():
            fresh=None
            try:
                # Capture by hwnd so occluding windows do not matter, and a
                # resized/moved/reopened Phone Link window reconnects automatically.
                target=phone_window()
                if not target:raise RuntimeError('phone_missing')
                active=frames
                if active is None or getattr(active,'hwnd',None)!=target['hwnd']:
                    fresh=WindowFrames(target); active=fresh
                else:
                    active.update_origin(target)
                full=active.frame(); active.resized=False
                box=locate_board(full)
                if not box:
                    if fresh:fresh.close()
                    self.refresh_events.put((token,None,'board_missing')); return
                image=full.crop(box)
                found=self.read_board_fresh(image,orientation)
                if found is None:
                    if fresh:fresh.close()
                    self.refresh_events.put((token,None,'board_unreadable')); return
                placement,new_orientation,known_turn=found
                x,y,x2,y2=box; ox,oy=active.origin
                candidate={'placement':placement,'image':image,
                           'area':{'left':ox+x,'top':oy+y,
                                   'width':x2-x,'height':y2-y},
                           'orientation':new_orientation,
                           'known_turn':known_turn,'frames':fresh}
                self.refresh_events.put((token,candidate,None))
            except Exception as e:
                logging.exception('Phone Link refresh failed')
                if fresh:fresh.close()
                self.refresh_events.put((token,None,str(e)))
        threading.Thread(target=work,daemon=True).start()

    def receive_refresh(self):
        while True:
            try:token,candidate,error=self.refresh_events.get_nowait()
            except queue.Empty:break
            if token!=self.tracking_id or not self.running:
                if isinstance(candidate,dict) and candidate.get('frames'):
                    candidate['frames'].close()
                continue
            self.refreshing=False; self.sync_signature=None; self.sync_count=0
            try:
                if candidate is not None and not error:
                    if candidate.get('frames'):
                        if self.phone_frames:self.phone_frames.close()
                        self.phone_frames=candidate['frames']
                        logging.info('Reconnected to Phone Link on refresh')
                    orientation=candidate.get('orientation',self.orientation)
                    # The colour at the bottom is a fact of the board; keep
                    # the suggestion side in step with it.
                    if getattr(self,'auto_color',None) is None or self.auto_color.get():
                        self.white.set(orientation)
                    accepted=self.adopt_checkmate_board(
                        candidate['area'],candidate['image'],
                        candidate['placement'],orientation,
                        known_turn=candidate.get('known_turn',False))
                    self.refresh_metadata_pending=False
                    if accepted:
                        self.tracking_paused=False
                        self.board_unavailable_since=None
                        self.set_scan_problem()
                        self.analyzed=None; self.draw(); self.update_history()
                        if not self.show_checkmate():
                            if self.board.turn==self.orientation and not self.busy:
                                self.analyze(self.board.copy())
                            elif self.board.turn!=self.orientation:
                                self.move.configure(text='Chờ đối thủ')
                                self.line.configure(text='')
                    else:
                        self.tracking_paused=True
                        self.set_scan_problem('board_unreadable')
                else:
                    self.tracking_paused=True
                    if error:self.set_scan_problem(error if error in ('phone_missing','board_missing','board_unreadable') else 'capture_error',error)
                    else:self.set_scan_problem('board_missing')
                    if error:
                        self.notify_error('Đồng bộ thế cờ',RuntimeError(error),
                                          'Đồng bộ thế cờ Phone Link')
                self.draw()
            except Exception as exc:
                self.tracking_paused=True
                logging.exception('Refresh synchronization failed')
                self.set_scan_problem('capture_error',str(exc))
                self.notify_error('Đồng bộ thế cờ',exc,'Đồng bộ thế cờ Phone Link')
            finally:
                self.scan_inflight=None; self.next_scan_at=0
    def place_main_beside_phone(self):
        bounds=self.screen_bounds or {'left':0,'top':0,'width':self.root.winfo_screenwidth(),'height':self.root.winfo_screenheight()}
        l,t=bounds['left'],bounds['top']; r,b=l+bounds['width'],t+bounds['height']
        a=self.area; ax,ay,aw,ah=a['left'],a['top'],a['width'],a['height']
        spaces=[(l+8,t+30,ax-l-16,b-t-48),(ax+aw+8,t+30,r-ax-aw-16,b-t-48),
                (l+8,t+30,r-l-16,ay-t-40),(l+8,ay+ah+8,r-l-16,b-ay-ah-16)]
        x,y,sw,sh=max(spaces,key=lambda p:min(p[2]/900,p[3]/620))
        width=max(720,min(1000,sw)); height=max(500,min(700,sh))
        self.root.state('normal')
        self.root.geometry(f'{width}x{height}{x:+d}{y:+d}')

    def square_scores(self,image,templates,orientation):
        f=self.features(image,orientation); initial=chess.Board()
        if not templates:return {}
        cache=getattr(self,'_score_cache',None)
        if cache is None or cache[0] is not templates:
            keys=list(templates)
            values=np.asarray([templates[t][0] for t in keys],dtype=np.float32)
            parity=np.asarray([templates[t][1] for t in keys])
            labels=[initial.piece_at(t).symbol() if initial.piece_at(t) else '.' for t in keys]
            groups={label:np.asarray([i for i,l in enumerate(labels) if l==label]) for label in set(labels)}
            cache=(templates,values,parity,groups); self._score_cache=cache
        _,values,parity,groups=cache
        squares=list(f); scores={}
        # Small batches keep memory use bounded while comparing all squares.
        for start in range(0,len(squares),8):
            batch=squares[start:start+8]
            pixels=np.asarray([f[s][0] for s in batch],dtype=np.float32)
            pars=np.asarray([f[s][1] for s in batch])
            distances=np.abs(pixels[:,None,:]-values[None,:,:]).mean(axis=2)
            distances+=2*(pars[:,None]!=parity[None,:])
            for i,s in enumerate(batch):
                scores[s]={label:float(distances[i,indices].min()) for label,indices in groups.items()}
        return scores
    def match(self, image, board=None, templates=None, orientation=None):
        board=board if board is not None else self.board
        templates=templates if templates is not None else self.templates
        scores=self.square_scores(image,templates,orientation)
        def cost(b):
            return sum(scores[s].get(b.piece_at(s).symbol() if b.piece_at(s) else '.',100) for s in chess.SQUARES)
        base=cost(board); bestcost=base; candidate=None; bestboard=None
        beam=[(base,board.copy(stack=False),[])]
        for depth in range(1,5):
            next_beam=[]
            for _,b,path in beam:
                for m in list(b.legal_moves):
                    child=b.copy(stack=False); child.push(m); d=cost(child)
                    next_beam.append((d,child,path+[m]))
                    if d+depth*.15 < bestcost:
                        bestcost=d+depth*.15; candidate=path+[m]; bestboard=child
            if not next_beam:break
            next_beam.sort(key=lambda item:item[0]); beam=next_beam[:12]
        if not candidate or base-bestcost<=1.0:return None
        close=sum(scores[s].get(bestboard.piece_at(s).symbol() if bestboard.piece_at(s) else '.',100) <= min(scores[s].values())+3 for s in chess.SQUARES)
        return candidate if close>=52 else None
    def tick(self,token):
        if not self.running or token!=self.tracking_id:return
        if self.scan_inflight==token:return
        self.scan_inflight=token
        area=self.area.copy(); board=self.board.copy(); templates=self.templates; orientation=self.orientation
        mode=self.mode; history=list(self.move_history); strip=self.strip_area; frames=self.phone_frames
        last_ocr=self.last_ocr
        grab=frames.crop if frames else self.capture
        def work():
            nonlocal frames
            try:
                if mode=='checkmate':
                    target=None
                    if frames is None or time.monotonic()-getattr(self,'last_phone_check',0)>1:
                        target=phone_window()
                        self.last_phone_check=time.monotonic()
                        if not target:raise RuntimeError('phone_missing')
                        if frames and getattr(frames,'hwnd',target['hwnd'])!=target['hwnd']:
                            # Phone Link reopened as a new window: reconnect
                            # to the new hwnd instead of stopping tracking.
                            logging.info('Phone Link window changed; reconnecting')
                            frames.close(); frames=None
                        elif frames:
                            frames.update_origin(target)
                    if frames is None:
                        fresh=WindowFrames(target)
                        try:
                            full=fresh.frame(); box=locate_board(full)
                            image=full.crop(box) if box else None
                            placement=self.read_tracked_checkmate(image,orientation,board) if image else None
                            if placement is None:
                                fresh.close()
                                problem='board_unreadable' if box and board_visible(image) else 'board_missing'
                                self.track_events.put((token,board.fen(),{'problem':problem},None)); return
                            x,y,x2,y2=box
                            new_area={'left':fresh.origin[0]+x,'top':fresh.origin[1]+y,
                                      'width':x2-x,'height':y2-y}
                            candidate={'placement':placement,'image':image,'area':new_area,'frames':fresh}
                            self.track_events.put((token,board.fen(),candidate,None)); return
                        except Exception:
                            fresh.close(); raise
                    if frames is not None and getattr(frames,'resized',False):
                        # Window resized: the old crop area is meaningless.
                        # Relocate the board in the full Phone Link frame.
                        frames.resized=False; self.last_relocate=time.monotonic()
                        full=frames.frame(); box=locate_board(full)
                        if not box:
                            self.track_events.put((token,board.fen(),
                                                   {'problem':'board_missing'},None)); return
                        x,y,x2,y2=box; image=full.crop(box)
                        placement=self.read_tracked_checkmate(image,orientation,board)
                        new_area={'left':frames.origin[0]+x,'top':frames.origin[1]+y,
                                  'width':x2-x,'height':y2-y}
                        candidate=({'placement':placement,'image':image,'area':new_area}
                                   if placement is not None else
                                   {'problem':'board_unreadable','area':new_area})
                        self.track_events.put((token,board.fen(),candidate,None)); return
                    image=grab(area)
                    placement=self.read_tracked_checkmate(image,orientation,board)
                    new_area=None
                    if placement is None and frames and time.monotonic()-self.last_relocate>2:
                        self.last_relocate=time.monotonic()
                        full=frames.frame(); box=locate_board(full)
                        if box:
                            x,y,x2,y2=box
                            alternative=full.crop(box)
                            placement=self.read_tracked_checkmate(alternative,orientation,board)
                            image=alternative
                            if placement is not None:
                                image=alternative
                                new_area={'left':frames.origin[0]+x,'top':frames.origin[1]+y,
                                          'width':x2-x,'height':y2-y}
                    candidate=({'placement':placement,'image':image,'area':new_area} if placement is not None
                               else {'problem':'board_unreadable' if board_visible(image) else 'board_missing'})
                    self.track_events.put((token,board.fen(),candidate,None))
                    return
                # Always watch the board itself, including in moves mode.
                # This detects both players even if the notation bar does not scroll.
                candidate=self.match(grab(area),board,templates,orientation) if templates else None
                if mode=='moves' and not candidate and time.monotonic()-last_ocr>10:
                    self.last_ocr=time.monotonic()
                    row=read_row(grab(strip),expected=len(history)//2+1); updated=extend_history(row,history)
                    if updated and updated[:len(history)]==history:
                        candidate=[chess.Move.from_uci(m) for m in updated[len(history):]] or None
                self.track_events.put((token,board.fen(),candidate,None))
            except Exception as e:
                logging.exception('Phone Link tracking scan failed')
                self.track_events.put((token,board.fen(),None,str(e)))
        try:threading.Thread(target=work,daemon=True).start()
        except Exception:
            self.scan_inflight=None
            raise

    def ensure_tracking(self):
        """Keep exactly one scan in flight, including after a manual refresh."""
        if not self.running:return
        now=time.monotonic()
        if self.refreshing:
            if now-self.refresh_started<20:return
            logging.warning('Refresh timed out; resuming live scans')
            self.refreshing=False; self.tracking_id+=1
            self.tracking_paused=True
        if self.scan_inflight!=self.tracking_id and now>=self.next_scan_at:
            self.tick(self.tracking_id)
    def receive_tracking(self):
        while True:
            try:token,fen,candidate,error=self.track_events.get_nowait()
            except queue.Empty:break
            if not self.running or token!=self.tracking_id:
                if isinstance(candidate,dict) and candidate.get('frames'):candidate['frames'].close()
                continue
            self.scan_inflight=None; self.next_scan_at=time.monotonic()+.25
            if isinstance(candidate,dict) and candidate.get('frames'):
                self.phone_frames=candidate['frames']
                logging.info('Reconnected to Phone Link')
            if self.mode=='checkmate' and not error:
                self.receive_checkmate(candidate)
                continue
            if error:
                self.read_failures+=1
                if self.mode=='checkmate':
                    self.tracking_paused=True
                    self.next_scan_at=time.monotonic()+1
                    if (error=='phone_missing' or self.read_failures>=2) and self.phone_frames:
                        self.phone_frames.close(); self.phone_frames=None
                logging.warning('Tracking read failed (%s): %s',self.read_failures,error)
                self.set_scan_problem('phone_missing' if error=='phone_missing' else 'capture_error',error)
            elif fen==self.board.fen():
                self.read_failures=0
                signature=tuple(m.uci() for m in candidate) if candidate else None
                if signature and signature==self.last_candidate:
                    before=self.board.copy(stack=False)
                    moves=list(candidate)
                    for m in moves:
                        self.last_moves[self.board.turn]=describe_move(self.board,m,self.orientation); self.board.push(m)
                        if self.mode=='moves':self.move_history.append(m.uci())
                    self.fen.set(self.board.fen()); self.update_history()
                    self.animate_moves(before,moves)
                    if self.mode=='moves':self.save_moves()
                    else:self.save_session()
                    logging.info('Position updated: %s',self.board.fen())
                    self.last_candidate=None
                else:self.last_candidate=signature
                if self.show_checkmate():continue
                if self.board.turn==self.orientation and self.analyzed!=self.board.fen() and not self.busy:
                    self.analyze(self.board.copy())
                elif self.board.turn!=self.orientation:
                    self.move.configure(text='Chờ đối thủ'); self.line.configure(text='')

    def board_unavailable(self,problem):
        was_paused=self.tracking_paused
        self.tracking_paused=True; self.sync_signature=None; self.sync_count=0
        now=time.monotonic()
        if getattr(self,'board_unavailable_since',None) is None:self.board_unavailable_since=now
        self.set_scan_problem(problem if now-self.board_unavailable_since>=2 else 'board_checking')
        if not was_paused:self.draw()

    def receive_checkmate(self,candidate):
        if candidate is None or candidate.get('problem'):
            self.board_unavailable(candidate.get('problem','board_missing') if candidate else 'board_missing')
            return
        if candidate.get('area'):self.area=candidate['area']
        placement=candidate['placement']; signature=placement.board_fen()
        if signature==self.sync_signature:self.sync_count+=1
        else:self.sync_signature=signature; self.sync_count=1
        if self.sync_count<2:
            self.tracking_paused=True
            return
        if signature!=self.board.board_fen():
            self.apply_checkmate(placement,candidate['image'])
        if signature!=self.board.board_fen():
            self.board_unavailable('board_unreadable')
            return
        if self.refresh_metadata_pending:
            if not getattr(self,'puzzle_active',False):
                self.sync_highlighted_move(candidate['image'])
            self.refresh_metadata_pending=False
            self.fen.set(self.board.fen()); self.update_history()
            self.analyzed=None; self.draw()
        was_paused=self.tracking_paused; self.tracking_paused=False
        self.board_unavailable_since=None
        self.set_scan_problem()
        if was_paused:self.draw()
        if self.show_checkmate():return
        if self.board.turn==self.orientation and self.analyzed!=self.board.fen() and not self.busy:
            self.analyze(self.board.copy())
        elif self.board.turn!=self.orientation:
            self.move.configure(text='Chờ đối thủ'); self.line.configure(text='')
    def receive_auto(self):
        while True:
            try:token,area,image,mon,error,row,sb,frames=self.auto_events.get_nowait()
            except queue.Empty:break
            if token!=self.tracking_id:
                if frames:frames.close()
                continue
            self.detecting=False
            self.update_tracking_buttons()
            self.screen_bounds=mon
            if error:
                problem='phone_missing' if error=='phone_missing' else 'capture_error'
                self.root.deiconify(); self.set_scan_problem(problem,error)
                messagebox.showwarning('Tìm bàn cờ',self.scan_problem_message,parent=self.root)
                continue
            if not area:
                self.root.deiconify()
                self.set_scan_problem('board_missing')
                messagebox.showwarning('Tìm bàn cờ',self.scan_problem_message,parent=self.root)
                continue
            strip=sb
            green=is_green_board(image)
            if self.puzzle_active:
                accepted=self.accept_puzzle(area,image)
            else:
                accepted=(self.accept_checkmate(area,image)
                          or self.accept_green_fallback(area,image)) if green else (
                    self.accept_move_row(area,image,row,strip,ask_turn=True)
                    or self.calibrate(area,image)
                    or self.restore_position(area,image,ask_turn=True))
            if not accepted:
                problem=getattr(self,'_green_reject_reason','board_unreadable') if green else 'board_unreadable'
                logging.warning('Board found but synchronization rejected (green=%s reason=%s size=%sx%s)',
                                green,problem,image.width,image.height)
                if frames:frames.close()
                self.root.deiconify()
                self.set_scan_problem(problem)
                messagebox.showwarning('Tìm bàn cờ',self.scan_problem_message,parent=self.root)
                continue
            self.set_scan_problem()
            if not self.start_after_scan:
                if frames:frames.close()
                self.root.deiconify(); self.status.configure(text='Đã quét thế cờ. Bấm Bắt đầu để theo dõi liên tục.')
                continue
            self.phone_frames=frames; self.manual_selection=False
            if not self.engine:self.choose()
            if self.engine:self.start_tracking()
            elif frames:frames.close(); self.phone_frames=None
    def cancel_analysis(self):
        """Invalidate old results and stop an obsolete engine search."""
        self.analysis_id=getattr(self,'analysis_id',0)+1
        cancel=getattr(self,'analysis_cancel',None)
        if cancel:cancel.set()
        active=getattr(self,'active_analysis',None)
        if active:
            try:active.stop()
            except Exception:logging.debug('Engine search already stopped',exc_info=True)

    def position_analysis_changed(self):
        self.cancel_analysis(); self.analyzed=None
        self.suggested_move=None; self.suggestion_fen=None
        if hasattr(self,'move'):self.move.configure(text='Đang cập nhật…')
        if hasattr(self,'line'):self.line.configure(text='')

    def analyze(self,b):
        if self.show_checkmate(b):return
        if b.turn != self.white.get():
            self.pending=False; self.move.configure(text='Chờ đối thủ'); self.line.configure(text=''); return
        if not self.engine:return
        if self.busy:self.pending=True; return
        self.busy=True; self.pending=False; self.analyzed=b.fen()
        self.analysis_id=getattr(self,'analysis_id',0)+1
        request_id=self.analysis_id
        self.move.configure(text='Đang phân tích…'); self.line.configure(text='')
        own_color=self.white.get(); engine=self.engine; orientation=self.orientation
        puzzle=getattr(self,'puzzle_active',False)
        cancel=threading.Event(); self.analysis_cancel=cancel
        def work():
            search=None
            try:
                if cancel.is_set():raise InterruptedError('Đã đổi thế cờ')
                search=engine.analysis(b,chess.engine.Limit(time=4.0 if puzzle else 2.0))
                self.active_analysis=search
                if cancel.is_set():search.stop()
                search.wait()
                info=search.info; pv=info.get('pv',[])
                score=info.get('score'); detail=''
                if score:
                    pov=score.pov(own_color); mate=pov.mate()
                    detail=(f'Chiếu hết sau {mate} nước' if mate and mate>0 else f'Nguy cơ bị chiếu hết sau {abs(mate)} nước' if mate and mate<0 else f'Đánh giá cho bạn {pov.score()/100:+.2f}') if mate!=0 else 'Thế chiếu hết'
                if puzzle and pv:
                    detail='\n'.join(filter(None,(detail,puzzle_line(b,pv))))
                self.events.put((b.fen(), describe_move(b,pv[0],orientation) if pv else 'Kết thúc', detail,
                                 pv[0] if pv else None,request_id))
            except Exception as e:self.events.put((b.fen(),'Lỗi',str(e),None,request_id))
            finally:
                if getattr(self,'active_analysis',None) is search:self.active_analysis=None
        threading.Thread(target=work,daemon=True).start()

    def poll(self):
        # Schedule first so a failed UI callback cannot permanently stop polling.
        self.root.after(150,self.poll)
        self.receive_auto(); self.receive_refresh(); self.receive_tracking()
        self.ensure_tracking()
        try:
            while True:
                fen,m,line,move,request_id=self.events.get_nowait(); self.busy=False
                if (request_id==self.analysis_id and fen==self.board.fen()
                        and self.board.turn==self.white.get()):
                    self.move.configure(text=m); self.line.configure(text=line)
                    if m=='Lỗi':
                        self.status.configure(text=friendly_error(line,'Phân tích bằng Stockfish'))
                    self.suggested_move=move; self.suggestion_fen=fen; self.draw()
                if self.pending:
                    self.pending=False; self.analyze(self.board.copy())
        except queue.Empty:pass
        if self.board.is_check():self.draw()
    def manual(self):
        try:
            b=chess.Board(self.fen.get());
            if not b.is_valid():raise ValueError('FEN không hợp lệ')
            self.stop_tracking(restore=False); self.board=b; self.draw()
            if not self.engine:self.choose()
            self.analyze(b)
        except Exception as e:
            logging.exception('Manual FEN analysis failed')
            self.notify_error('FEN',e,'Phân tích FEN')
    def close(self):
        self.stop_tracking(restore=False)
        try:
            if self.engine:self.engine.close()
        except Exception as exc:
            logging.exception('Could not shut down Stockfish')
            self.notify_error('Stockfish',exc,'Đóng Stockfish')
        finally:
            self.root.destroy()
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(); parser.add_argument('--fen'); parser.add_argument('--black',action='store_true'); parser.add_argument('--auto',action='store_true'); args=parser.parse_args()
    root=ctk.CTk(); app=App(root,args.fen,args.black)
    if args.auto:
        root.withdraw(); root.after(600,app.auto_find)
    root.mainloop()
