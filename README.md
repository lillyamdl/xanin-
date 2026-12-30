<p align="center">
  <img src="capa.png" width="520" alt="xanin">
</p>

<p align="center">
  <img src="docs/icon.png" width="72" alt="xanin icon"><br>
  <b>A desktop kitty for Windows that types along with you.</b><br><br>
  <a href="../../releases/latest"><b>⬇️ Download xanin.exe</b></a>
</p>

<p align="center"><img src="docs/bow.svg" width="260" alt="Orange kitty with a bow, typing"></p>

## 🎀 Wardrobe

| Bow | Christmas | São João |
|:---:|:---:|:---:|
| <img src="docs/bow.svg" width="200"> | <img src="docs/christmas.svg" width="200"> | <img src="docs/saojoao.svg" width="200"> |
| **Halloween** | **Calico fur** | **Your birthday** |
| <img src="docs/halloween.svg" width="200"> | <img src="docs/calico.svg" width="200"> | <img src="docs/birthday.svg" width="200"> |

## 🐾 Make it yours

Fur (orange, calico), outfit (bow, Christmas, São João, Halloween), bow color, size, transparency
and a bubble showing the key you press. You can name your kitty, and if you enter your birthday,
it wears a party hat on the day.
Open the panel from the icon next to the clock or by right-clicking the cat.

The app's interface is currently in Portuguese.

<p align="center"><img src="docs/panel.png" width="620" alt="Customization panel design"></p>

## ⬇️ Download
Go to **Releases**, download `xanin.exe` and open it. The app isn't code-signed, so Windows may show a
SmartScreen warning ("More info" > "Run anyway"). Only do this if you downloaded it from this repository.

## 🔒 Privacy
The app listens to your keyboard and mouse only to animate the cat. What you type is never saved or sent,
and the cat closes its eyes in password fields. The only thing stored is your settings (including the name
and birthday, if you add them), in `.xanin.json` in your user folder.

## 🛠️ Run from source
    pip install pynput PySide6 uiautomation
    pythonw xanin.py
