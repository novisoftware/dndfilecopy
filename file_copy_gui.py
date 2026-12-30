"""
ファイルコピーGUIツール
- ドラッグドロップでディレクトリを設定できる
- ドラッグドロップでファイルをコピーできる
- 連番を付けて保存
- 設定は次回起動時に保持
"""

import tkinter as tk
from tkinter import messagebox, filedialog
import json
import os
import shutil
import uuid
from pathlib import Path
from datetime import datetime

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    HAS_DND = True
except ImportError:
    HAS_DND = False
    print("Warning: tkinterdnd2 is not installed.")
    print("Run: pip install tkinterdnd2")

try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False
    print("Warning: Pillow is not installed.")
    print("Run: pip install Pillow")

# 画像ファイルの拡張子
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff"}

class FileCopyGUI:
    CONFIG_FILE = "file_copy_config.json"
    
    def __init__(self, root):
        self.root = root
        self.root.title("ファイルコピーツール")
        self.root.geometry("600x800")
        self.root.resizable(True, True)
        
        self.dest_folder = None
        self.move_mode = False  # False=コピー, True=移動
        self.minimized = False  # 最小化状態
        self.normal_geometry = None  # 通常時のジオメトリ
        self.minimized_geometry = "200x400"  # 最小化時のジオメトリ
        self.log_history = []  # ログ履歴を保持
        self.current_photo_image = None  # 現在表示している画像を保持（ガベージコレクション対策）
        self.load_config()
        
        # 保存されたジオメトリを適用
        self.root.geometry(self.normal_geometry or "600x800")
        
        self.setup_ui()
        
        # ウィンドウ終了時に設定を保存
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # ドラッグドロップが利用可能な場合、設定
        if HAS_DND:
            self.setup_drag_drop()
        
        # 前回の状態が最小化だった場合、復元ではなく最小化状態で開始
        self.root.after(100, self._restore_previous_state)
    
    def load_config(self):
        """設定ファイルから保存先フォルダを読み込む"""
        try:
            if os.path.exists(self.CONFIG_FILE):
                with open(self.CONFIG_FILE, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.dest_folder = config.get('dest_folder')
                    # フォルダが実在するか確認
                    if self.dest_folder and not os.path.isdir(self.dest_folder):
                        self.dest_folder = None
                    # ウィンドウジオメトリを読み込む（通常時と最小化時）
                    self.normal_geometry = config.get('normal_geometry', "600x800")
                    self.minimized_geometry = config.get('minimized_geometry', "200x400")
                    # コピー/移動モードを読み込む
                    self.move_mode = config.get('move_mode', False)
                    # 最小化状態を読み込む
                    self.minimized = config.get('is_minimized', False)
        except Exception as e:
            messagebox.showerror("エラー", f"設定ファイルの読み込みに失敗: {e}")
    
    def save_config(self):
        """設定ファイルに保存先フォルダを保存"""
        try:
            with open(self.CONFIG_FILE, 'w', encoding='utf-8') as f:
                config = {
                    'dest_folder': self.dest_folder,
                    'normal_geometry': self.normal_geometry,
                    'minimized_geometry': self.minimized_geometry,
                    'move_mode': self.move_mode,
                    'is_minimized': self.minimized
                }
                json.dump(config, f, ensure_ascii=False)
        except Exception as e:
            messagebox.showerror("エラー", f"設定ファイルの保存に失敗: {e}")
    
    def setup_ui(self):
        """UIを構築"""
        # タイトル
        title_label = tk.Label(
            self.root, 
            text="ファイルコピーツール", 
            font=("Arial", 16, "bold")
        )
        title_label.pack(pady=10)
        
        # 説明（ダブルクリックで最小化）
        self.info_label = tk.Label(
            self.root,
            text="1. 下のエリアにフォルダをドラッグ&ドロップして保存先を設定\n"
                 "2. 操作モードを「コピー」または「移動」から選択\n"
                 "3. 次のエリアにファイルをドラッグ&ドロップして処理\n"
                 "4. 連番ファイル名で保存されます",
            justify=tk.LEFT,
            wraplength=550,
            cursor="hand2"
        )
        self.info_label.pack(pady=10, padx=10, fill=tk.X)
        self.info_label.bind('<Double-Button-1>', lambda e: self.toggle_minimize())
        
        # 保存先フォルダ設定エリア
        folder_frame = tk.LabelFrame(self.root, text="保存先フォルダ", padx=10, pady=10)
        folder_frame.pack(fill=tk.BOTH, expand=False, padx=10, pady=10)
        
        self.folder_label = tk.Label(
            folder_frame,
            text=self.dest_folder or "フォルダをドラッグ&ドロップ",
            bg="lightblue" if HAS_DND else "lightgray",
            fg="black",
            font=("Arial", 10),
            wraplength=550,
            justify=tk.LEFT,
            height=3
        )
        self.folder_label.pack(fill=tk.BOTH, expand=True)
        
        if HAS_DND:
            self.folder_label.drop_target_register(DND_FILES)
            self.folder_label.dnd_bind('<<Drop>>', self.on_folder_drop)
        
        # フォルダ選択ボタン
        button_frame = tk.Frame(folder_frame)
        button_frame.pack(fill=tk.X, pady=(10, 0))
        
        browse_btn = tk.Button(button_frame, text="フォルダを選択", command=self.browse_folder)
        browse_btn.pack(side=tk.LEFT, padx=5)
        
        clear_btn = tk.Button(button_frame, text="クリア", command=self.clear_folder)
        clear_btn.pack(side=tk.LEFT, padx=5)
        
        rename_btn = tk.Button(button_frame, text="連番の振り直し", command=self.rename_image_files_by_date)
        rename_btn.pack(side=tk.LEFT, padx=5)
        
        # 操作モード選択
        mode_frame = tk.Frame(self.root)
        mode_frame.pack(fill=tk.X, padx=10, pady=5)
        
        mode_label = tk.Label(mode_frame, text="操作:", font=("Arial", 10))
        mode_label.pack(side=tk.LEFT, padx=5)
        
        self.mode_var = tk.BooleanVar(value=self.move_mode)
        copy_radio = tk.Radiobutton(
            mode_frame, 
            text="コピー", 
            variable=self.mode_var, 
            value=False,
            command=self.on_mode_change
        )
        copy_radio.pack(side=tk.LEFT, padx=5)
        
        move_radio = tk.Radiobutton(
            mode_frame, 
            text="移動", 
            variable=self.mode_var, 
            value=True,
            command=self.on_mode_change
        )
        move_radio.pack(side=tk.LEFT, padx=5)
        
        # ファイルコピーエリア（優先度高、正方形）
        self.copy_frame = tk.LabelFrame(self.root, text="ファイル処理エリア", padx=10, pady=10)
        self.copy_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        self.copy_label = tk.Label(
            self.copy_frame,
            text="ここにドロップ" if HAS_DND else "tkinterdnd2をインストールしてください",
            bg="lightgreen" if HAS_DND else "lightgray",
            fg="black",
            font=("Arial", 10),
            wraplength=550,
            justify=tk.CENTER
        )
        self.copy_label.pack(fill=tk.BOTH, expand=True)
        
        # ダブルクリックで最小化/復元
        self.copy_label.bind('<Double-Button-1>', lambda e: self.toggle_minimize())
        
        if HAS_DND:
            self.copy_label.drop_target_register(DND_FILES)
            self.copy_label.dnd_bind('<<Drop>>', self.on_file_drop)
        
        # 画像表示エリア（優先度低、残りスペース）
        self.image_frame = tk.Frame(self.root, bg="lightgray", relief=tk.SUNKEN, borderwidth=2)
        # self.image_frame.pack(fill=tk.BOTH, expand=False, padx=10, pady=10)
        self.image_frame.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)
        
        self.image_label = tk.Label(self.image_frame, bg="lightgray")
        self.image_label.pack(fill=tk.BOTH, expand=True)
        
        # ログエリア
        log_frame = tk.LabelFrame(self.root, text="ログ", padx=10, pady=10)
        log_frame.pack(fill=tk.BOTH, expand=False, padx=10, pady=10)
        
        scrollbar = tk.Scrollbar(log_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.log_text = tk.Text(
            log_frame,
            height=4,
            yscrollcommand=scrollbar.set,
            font=("Courier", 9)
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.log_text.yview)
        
        # ログ履歴を復元
        for log_msg in self.log_history:
            self.log_text.insert(tk.END, log_msg)
        if self.log_history:
            self.log_text.see(tk.END)
        
        # ステータスバー
        self.status_label = tk.Label(
            self.root,
            text="準備完了",
            anchor=tk.W,
            relief=tk.SUNKEN
        )
        self.status_label.pack(fill=tk.X, padx=5, pady=5)
        
        # copy_labelを初期化
        self.update_copy_label()
    
    def setup_drag_drop(self):
        """ドラッグドロップのセットアップ"""
        pass  # UIセットアップで済み
    
    def toggle_minimize(self):
        """ウィンドウの最小化/復元をトグル"""
        if self.minimized:
            # 復元
            self.restore_window()
        else:
            # 最小化
            self.minimize_window()
    
    def minimize_window(self):
        """ウィンドウを最小化"""
        # 通常時のジオメトリを保存
        self.normal_geometry = self.root.geometry()
        self.minimized = True
        
        # すべてのウィジェットを非表示
        for widget in self.root.winfo_children():
            widget.pack_forget()
        
        # ウィンドウサイズを200x400に設定（200x200の正方形2つ分）
        self.root.geometry("200x400")
        self.minimized_geometry = "200x400"  # 最小化時のサイズを保存
        self.root.update_idletasks()
        
        # ファイル処理エリア（200x200、正方形）
        self.copy_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.copy_frame.config(height=200, width=200)
        self.copy_frame.pack_propagate(False)  # サイズを固定
        
        # 画像表示エリア（200x200、正方形）
        self.image_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.image_frame.config(height=200, width=200)
        self.image_frame.pack_propagate(False)  # サイズを固定
        
        # ウィンドウをリサイズ可能にする
        self.root.resizable(True, True)
        
        # ドラッグドロップを設定
        if HAS_DND:
            self.root.drop_target_register(DND_FILES)
            self.root.dnd_bind('<<Drop>>', self.on_file_drop)
            # copy_labelにもドロップターゲットを登録
            self.copy_label.drop_target_register(DND_FILES)
            self.copy_label.dnd_bind('<<Drop>>', self.on_file_drop)
    
    def restore_window(self):
        """ウィンドウを復元"""
        self.minimized = False
        
        # ウィンドウサイズを復元
        if self.normal_geometry:
            self.root.geometry(self.normal_geometry)
        self.root.resizable(True, True)
        
        # すべてのウィジェットを削除して再構築
        for widget in self.root.winfo_children():
            widget.destroy()
        
        # UIを再構築
        self.setup_ui()
    
    def _restore_previous_state(self):
        """前回の状態（最小化/通常）を復元"""
        if self.minimized:
            # 最小化状態で再開
            self.toggle_minimize()
    
    def on_closing(self):
        """ウィンドウ終了時に設定を保存"""
        self.save_config()
        self.root.destroy()
    
    def on_mode_change(self):
        """操作モード変更イベント"""
        self.move_mode = self.mode_var.get()
        self.save_config()
        # ラベルフレームのテキストを更新
        mode_text = "ファイル移動エリア" if self.move_mode else "ファイルコピーエリア"
        self.copy_frame.config(text=mode_text)
        # copy_labelも更新
        self.update_copy_label()
    
    def update_copy_label(self):
        """copy_labelのテキストを更新"""
        if self.dest_folder:
            mode_text = "に移動" if self.move_mode else "にコピー"
            folder_name = os.path.basename(self.dest_folder)
            label_text = f"{folder_name}\n{mode_text}"
        else:
            label_text = "ここにドロップ"
        self.copy_label.config(text=label_text)
    
    def on_folder_drop(self, event):
        """フォルダドロップイベント"""
        files = self.parse_drop_files(event.data)
        if files:
            folder = files[0]
            if os.path.isdir(folder):
                self.dest_folder = folder
                self.save_config()
                self.update_folder_display()
                self.update_copy_label()
                self.log(f"保存先を設定: {folder}")
                self.status_label.config(text=f"保存先: {folder}")
                # 画像表示をクリア
                self.image_label.config(image='')
                self.current_photo_image = None
            else:
                messagebox.showwarning("警告", "フォルダを選択してください")
    
    def on_file_drop(self, event):
        """ファイルドロップイベント"""
        files = self.parse_drop_files(event.data)
        if not files:
            return
        
        # ドロップされたパスを分類
        folders = []
        file_list = []
        
        for path in files:
            if os.path.isdir(path):
                folders.append(path)
            elif os.path.isfile(path):
                file_list.append(path)
        
        # フォルダが含まれている場合は最初のフォルダを移動先に設定
        if folders:
            folder = folders[0]
            self.dest_folder = folder
            self.save_config()
            self.update_folder_display()
            self.update_copy_label()
            self.log(f"保存先を設定: {folder}")
            self.status_label.config(text=f"保存先: {folder}")
            # 画像表示をクリア
            self.image_label.config(image='')
            self.current_photo_image = None
        
        # ファイルがある場合は処理
        if file_list:
            if not self.dest_folder:
                messagebox.showerror("エラー", "先に保存先フォルダを設定してください")
                return
            self.handle_files(file_list)
    
    def parse_drop_files(self, data):
        """ドロップデータをファイルパスリストに変換"""
        # Windows の場合、パスが波括弧 {} で囲まれている可能性がある
        if isinstance(data, str):
            # 波括弧で囲まれたパスを処理
            files = []
            current_path = ""
            in_braces = False
            
            i = 0
            while i < len(data):
                if data[i] == '{':
                    in_braces = True
                    i += 1
                elif data[i] == '}':
                    in_braces = False
                    if current_path:
                        files.append(current_path)
                        current_path = ""
                    i += 1
                elif data[i] == ' ' and not in_braces:
                    if current_path:
                        files.append(current_path)
                        current_path = ""
                    i += 1
                else:
                    current_path += data[i]
                    i += 1
            
            if current_path:
                files.append(current_path)
            
            return files
        return []
    
    def browse_folder(self):
        """ファイルダイアログでフォルダを選択"""
        # 現在設定されているフォルダを起点にする
        initial_dir = self.dest_folder if self.dest_folder and os.path.isdir(self.dest_folder) else None
        folder = filedialog.askdirectory(title="保存先フォルダを選択", initialdir=initial_dir)
        if folder:
            self.dest_folder = folder
            self.save_config()
            self.update_folder_display()
            self.update_copy_label()
            self.log(f"保存先を設定: {folder}")
            self.status_label.config(text=f"保存先: {folder}")
            # 画像表示をクリア
            self.image_label.config(image='')
            self.current_photo_image = None
    
    def clear_folder(self):
        """保存先フォルダをクリア"""
        self.dest_folder = None
        self.save_config()
        self.update_folder_display()
        self.update_copy_label()
        self.log("保存先をクリア")
        self.status_label.config(text="保存先が設定されていません")
        # 画像表示をクリア
        self.current_photo_image = None
        self.image_label.config(image='')
    
    def update_folder_display(self):
        """保存先フォルダ表示を更新"""
        if self.dest_folder:
            self.folder_label.config(text=self.dest_folder, fg="darkgreen")
        else:
            self.folder_label.config(text="ここにドロップ", fg="gray")
    
    def handle_files(self, files):
        """ファイルをコピーまたは移動"""
        last_dest_path = None
        for file_path in files:
            if not os.path.isfile(file_path):
                continue
            
            try:
                # 移動先ディレクトリに同一内容のファイルが既に存在するか確認
                identical_file = self.find_identical_file(file_path)
                if identical_file:
                    self.log(f"スキップ: {os.path.basename(file_path)} (同一内容: {os.path.basename(identical_file)})")
                    continue
                
                # 新しいコピー先パスを取得
                dest_path = self.get_destination_path(file_path)
                
                if self.move_mode:
                    # 移動
                    shutil.move(file_path, dest_path)
                    action = "移動"
                else:
                    # コピー
                    shutil.copy2(file_path, dest_path)
                    action = "コピー"
                
                self.log(f"{action}成功: {os.path.basename(dest_path)}")
                last_dest_path = dest_path
            except Exception as e:
                action = "移動" if self.move_mode else "コピー"
                self.log(f"エラー: {os.path.basename(file_path)} - {str(e)}")
                messagebox.showerror("エラー", f"{action}に失敗: {str(e)}")
        
        # 最後に処理したファイルが画像の場合、表示
        if last_dest_path:
            self.display_image(last_dest_path)
    
    def get_destination_path(self, source_file):
        """コピー先のパスを取得（数字の連番を自動付与）"""
        filename = os.path.basename(source_file)
        name, ext = os.path.splitext(filename)
        
        # ディレクトリ内の既存ファイルから最大の数字を探す
        max_number = 0
        for file in os.listdir(self.dest_folder):
            file_path = os.path.join(self.dest_folder, file)
            if os.path.isfile(file_path):
                file_name, file_ext = os.path.splitext(file)
                # ファイル名が数字のみか確認
                if file_name.isdigit():
                    max_number = max(max_number, int(file_name))
        
        # 次の番号を計算
        next_number = max_number + 1
        new_filename = f"{next_number}{ext}"
        dest_path = os.path.join(self.dest_folder, new_filename)
        
        return dest_path
    
    def log(self, message):
        """ログを表示および履歴に追加"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_message = f"[{timestamp}] {message}\n"
        # 履歴に追加
        self.log_history.append(log_message)
        # UIが存在すれば表示
        if hasattr(self, 'log_text') and self.log_text.winfo_exists():
            self.log_text.insert(tk.END, log_message)
            self.log_text.see(tk.END)
    
    def files_are_identical(self, file1, file2):
        """2つのファイルが同一内容か確認（ファイルサイズが同じ場合のみチェック）"""
        try:
            # ファイルサイズをチェック
            if os.path.getsize(file1) != os.path.getsize(file2):
                return False
            
            # ファイル内容を比較
            with open(file1, 'rb') as f1, open(file2, 'rb') as f2:
                return f1.read() == f2.read()
        except Exception:
            return False
    
    def find_identical_file(self, source_file):
        """移動先ディレクトリ内で、同じ拡張子・同じサイズ・同一内容のファイルを探す"""
        if not self.dest_folder:
            return None
        
        try:
            ext = os.path.splitext(source_file)[1].lower()
            source_size = os.path.getsize(source_file)
            
            for file in os.listdir(self.dest_folder):
                file_path = os.path.join(self.dest_folder, file)
                if os.path.isfile(file_path):
                    # 同じ拡張子と同じサイズのファイルを探す
                    file_ext = os.path.splitext(file)[1].lower()
                    if file_ext == ext and os.path.getsize(file_path) == source_size:
                        # 内容が同一か確認
                        if self.files_are_identical(source_file, file_path):
                            return file_path
        except Exception:
            pass
        
        return None
    
    def rename_image_files_by_date(self):
        """対象フォルダの画像ファイルを日付順に連番でリネーム"""
        if not self.dest_folder:
            messagebox.showerror("エラー", "先に保存先フォルダを設定してください")
            return
        
        # 確認ダイアログを表示
        confirm_message = f"フォルダ\n{self.dest_folder}\nのすべての画像ファイルを日付順の連番にリネームします。\n\nよろしいですか?"
        if not messagebox.askyesno("確認", confirm_message):
            return
        
        # フォルダ内の画像ファイルを取得
        image_files = []
        try:
            for file in os.listdir(self.dest_folder):
                file_path = os.path.join(self.dest_folder, file)
                if os.path.isfile(file_path):
                    ext = os.path.splitext(file)[1].lower()
                    if ext in IMAGE_EXTENSIONS:
                        mtime = os.path.getmtime(file_path)
                        image_files.append((file_path, mtime, ext))
        except Exception as e:
            messagebox.showerror("エラー", f"ファイル一覧取得に失敗: {e}")
            return
        
        if not image_files:
            messagebox.showinfo("情報", "画像ファイルが見つかりません")
            return
        
        # 日付でソート（古い順）
        image_files.sort(key=lambda x: x[1])
        
        # 1. 変更前→変更後のマッピングを作成
        rename_map = {}  # バッティングなし: {old_path: new_path}
        temp_rename_map = {}  # バッティングあり: {old_path: (uuid_path, final_path)}
        
        for index, (file_path, _, ext) in enumerate(image_files, 1):
            new_filename = f"{index}{ext}"
            new_path = os.path.join(self.dest_folder, new_filename)
            
            # 変更する必要がないかチェック
            if new_path == file_path:
                self.log(f"スキップ: {os.path.basename(file_path)} (既に正しい名前)")
                continue
            
            # バッティングするかチェック
            if os.path.exists(new_path):
                # バッティング - 一時的なUUID名に
                uuid_filename = f"{uuid.uuid4()}{ext}"
                uuid_path = os.path.join(self.dest_folder, uuid_filename)
                temp_rename_map[file_path] = (uuid_path, new_path)
            else:
                # バッティングしない
                rename_map[file_path] = new_path
        
        # 2. リネーム実行
        try:
            # 1. バッティングするファイルをUUID名にリネーム
            for old_path, (uuid_path, _) in temp_rename_map.items():
                os.rename(old_path, uuid_path)
                self.log(f"一時リネーム: {os.path.basename(old_path)} → {os.path.basename(uuid_path)}")
            
            # 2. バッティングしないファイルをリネーム
            for old_path, new_path in rename_map.items():
                os.rename(old_path, new_path)
                self.log(f"リネーム: {os.path.basename(old_path)} → {os.path.basename(new_path)}")
            
            # 3. UUID名から最終名にリネーム
            for _, (uuid_path, new_path) in temp_rename_map.items():
                if os.path.exists(uuid_path):
                    # バッティングが解決したか確認（グループ内の複数ファイルがある場合用）
                    if not os.path.exists(new_path):
                        os.rename(uuid_path, new_path)
                        self.log(f"リネーム: {os.path.basename(uuid_path)} → {os.path.basename(new_path)}")
                    else:
                        # スキップ（同じ名前で既に存在）
                        self.log(f"スキップ: {os.path.basename(uuid_path)} (対象名が既に存在)")
            
            messagebox.showinfo("完了", "画像ファイルの連番を振りなおしました")
        except Exception as e:
            messagebox.showerror("エラー", f"リネームに失敗: {e}")
            self.log(f"エラー: リネーム失敗 - {str(e)}")
    
    def display_image(self, file_path):
        """画像ファイルを表示"""
        if not HAS_PIL:
            return
        
        ext = os.path.splitext(file_path)[1].lower()

        if ext not in IMAGE_EXTENSIONS:
            # 画像ファイルでない場合、表示をクリア
            self.image_label.config(image='')
            self.current_photo_image = None
            return
        
        try:
            # 画像を開く
            image = Image.open(file_path)
            
            # ウィンドウのサイズに合わせてリサイズ
            # image_labelのサイズを取得（更新が必要）
            self.image_label.update()
            label_width = self.image_label.winfo_width()
            label_height = self.image_label.winfo_height()
            
            # 有効なサイズか確認
            if label_width <= 1 or label_height <= 1:
                label_width = 400
                label_height = 300
            
            # アスペクト比を保持してリサイズ
            image.thumbnail((label_width, label_height), Image.Resampling.LANCZOS)
            
            # PhotoImageに変換
            photo_image = ImageTk.PhotoImage(image)
            
            # ラベルに表示
            self.image_label.config(image=photo_image)
            self.current_photo_image = photo_image  # ガベージコレクション対策
        except Exception as e:
            # 画像読み込み失敗時は表示をクリア
            self.image_label.config(image='')
            self.current_photo_image = None


def main():
    if HAS_DND:
        root = TkinterDnD.Tk()
    else:
        root = tk.Tk()
    
    app = FileCopyGUI(root)
    try:
        root.mainloop()
    except KeyboardInterrupt:
        exit(0)


if __name__ == "__main__":
    main()
