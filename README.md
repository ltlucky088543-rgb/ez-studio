# EZ: a coding language that says what it does

EZ is a small, beginner-friendly programming language. Each line reads like what it does:

```
x -= 10              # x goes down by 10
forever {            # do this forever
    say "hi"
}
```

## EZ Studio: drag blocks or type, and watch a turtle

The easiest way to use EZ. **Double-click `studio.bat`**, or run:

```powershell
python studio.py
```

Your web browser opens EZ Studio:

- **Drag blocks** from the left into the middle to build a program. Drop a block inside `forever`, `repeat` or `if` to put it inside. Drag a block back to the left to delete it.
- **Or type code**: switch to "Type code" at the top. Your blocks turn into code, and code turns back into blocks. In Type mode, clicking a block on the left types its code for you.
- **White slots** take numbers, `"text in quotes"`, or variables. The **Values** section at the bottom of the left side has ready-made values (`random 1 to 10`, `key_pressed("space")`...) you can drag onto a slot.
- **Copy and paste:** click a block to select it (it gets a blue outline), then:
  - **Ctrl+C** copies, **Ctrl+V** pastes below the selected block, **Ctrl+X** cuts, **Ctrl+D** duplicates, and **Delete** deletes.
  - **Right-click** a block for the same options, plus "Copy to" another sprite.
  - **Drag a block onto a sprite** under the stage to copy it there.
  - You can even paste EZ code copied from anywhere, and it turns into blocks.
- **Sprites:** click **+ Sprite** under the stage to add a character (pick from 48 costumes). Click a sprite to edit its code, and drag sprites around the stage to place them. See [Sprites](#sprites) below.
- Press **▶ Run** (or Ctrl+Enter). Every sprite acts out its own code at the same time, and anything you `say` appears in a speech bubble and in the Output box. **■ Stop** stops it.
- If something's wrong, the block (or line) with the problem is outlined in red with a hint.
- **Open** has all the examples. **Save** keeps your program in the `my programs` folder.

Keep the black terminal window open while you use the studio. Close it (or press Ctrl+C in it) when you're done.

### Draw your own sprites

- To draw a brand-new sprite, click **+ Sprite**, then **🖌️ Draw your own**.
- To draw a sprite's costume, select the sprite and click the **🖌️** button next to its costume (above the sprite list). If it's an emoji or the turtle, you start from that picture and can change it. If it's already a drawing, you edit it.
- Tools: ✏️ pen, 🧽 eraser, 🪣 fill, 📏 line, ⬛ box, ⚫ circle (tick "Filled" for solid shapes) and 💧 pick a color. There are 16 colors plus any color you like, a brush size slider, ↶ undo / ↷ redo (Ctrl+Z / Ctrl+Y), ⇋ flip and 🗑 clear.
- The **+** in the middle is where the sprite turns around.
- Give the drawing a name and press **✓ Done**. To make a second frame for an animation, edit a drawing, change it, and save it under a **new name**. The first one stays too.
- In code a drawing is a costume like any other: `costume "my drawing"`, or animate with `costumes ["frame1", "frame2"]` and `next costume`.
- Your drawings appear first in every costume list, and they're saved inside your `.ez` file (as `picture` lines at the end).

### Sprites

A project has code for **the Stage** plus code for **each sprite**:

- When you press Run, the Stage's code runs first, then every sprite's code runs at the same time.
- Each sprite has its own variables. Variables made in the **Stage's** code (like `score = 0`) are **shared** by every sprite, so any sprite can do `score += 1`.
- Sprites can notice each other: `touching("Mouse")`, `distance_to("Mouse")`, `point towards "Mouse"`.
- If one sprite's code has a mistake, everything stops and the studio jumps to that sprite with the block outlined in red.

Saved projects are ordinary `.ez` files. The Stage's code comes first, then a section for each sprite:

```
score = 0
background "honeydew"

sprite "Cat" costume "🐱" at -150, 0 {
    forever {
        if key_pressed("right") {
            move right 6
        }
    }
}

sprite "Mouse" costume "🐭" at 150, 0 {
    forever {
        if touching("Cat") {
            score += 1
            say "Caught {score} times"
        }
    }
}
```

### Every Scratch block, in EZ

Every block from Scratch's Motion, Looks, Sound, Events, Control, Sensing, Operators, Variables, My Blocks, Pen, Music and Text to Speech sections is in EZ Studio's palette. Here is the EZ code each one becomes. Most of these only work in the studio, but the operators, lists, `ask`, `answer`, `timer`, `think` and `stop this script` work in the terminal too.

**Motion**
| Block | EZ code |
|---|---|
| move steps / turn right / turn left | `move 10 steps` · `turn right 15 degrees` · `turn left 15 degrees` |
| go to random position / mouse / sprite | `go to random` · `go to mouse` · `go to "Cat"` |
| go to x: y: | `go to 0, 0` (the middle is 0, 0; the edges are x ±240, y ±180) |
| glide to random / mouse / sprite | `glide to random in 1 second` · `glide to "Cat" in 1 second` |
| glide to x: y: | `glide to 100, 50 in 1 second` |
| point in direction / point towards | `point in direction 90` (0 up, 90 right) · `point towards mouse` · `point towards "Cat"` |
| change x by / set x to / change y by / set y to | `x_position += 10` · `x_position = 0` · `y_position += 10` · `y_position = 0` |
| if on edge, bounce | `bounce` |
| set rotation style | `set rotation style "left-right"` (or `"don't rotate"`, `"all around"`) |
| x position / y position / direction | `x_position` · `y_position` · `direction` |

**Looks**
| Block | EZ code |
|---|---|
| say / say for secs | `say "Hi!"` · `say "Hi!" for 2 seconds` |
| think / think for secs | `think "Hmm..."` · `think "Hmm..." for 2 seconds` |
| switch costume / next costume | `costume "🐱"` · `costume 2` · `next costume` (make a list with `costumes ["🐱", "😺"]`) |
| switch backdrop / and wait / next backdrop | `backdrop "night"` · `backdrop "night" and wait` · `next backdrop` (make a list with `backdrops ["white", "black"]`; backdrops are color names) |
| change size by / set size to | `change size by 10` · `set size to 150%` |
| change / set / clear effect | `change color effect by 25` · `set ghost effect to 50` · `clear graphic effects` (effects: color, fisheye, whirl, pixelate, mosaic, brightness, ghost) |
| show / hide | `show` · `hide` |
| go to front/back layer, go forward/backward layers | `go to front layer` · `go to back layer` · `go forward 1 layers` · `go backward 1 layers` |
| costume number/name, backdrop number/name, size | `costume_number` · `costume_name` · `backdrop_number` · `backdrop_name` · `size` |

**Sound** (all sounds are made up by the studio itself: `"pop"`, `"beep"`, `"boing"`, `"coin"`, `"laser"`, `"jump"`, `"whoosh"`, `"explosion"`, `"chime"`, `"click"`, `"zap"`, `"meow"`, `"win"`, `"lose"`)
| Block | EZ code |
|---|---|
| play sound until done / start sound / stop all sounds | `play sound "pop" until done` · `start sound "pop"` · `stop all sounds` |
| change / set / clear sound effects | `change pitch effect by 10` · `set pan effect to -100` · `clear sound effects` |
| change volume by / set volume to / volume | `change volume by -10` · `set volume to 100%` · `volume` |

**Events**
| Block | EZ code |
|---|---|
| when ▶ clicked | the sprite's code (or `when run clicked { ... }` for more scripts) |
| when key pressed | `when key "space" pressed { ... }` (`"any"` works too) |
| when this sprite clicked | `when clicked { ... }` (in the Stage's code: when the stage is clicked) |
| when backdrop switches to | `when backdrop switches to "night" { ... }` |
| when timer / loudness > | `when timer > 10 { ... }` · `when loudness > 20 { ... }` |
| when I receive / broadcast / broadcast and wait | `when I receive "start" { ... }` · `broadcast "start"` · `broadcast "start" and wait` |

**Control**
| Block | EZ code |
|---|---|
| wait / repeat / forever / if / if else | `wait 1 seconds` · `repeat 10 { }` · `forever { }` · `if x > 5 { } else { }` |
| wait until / repeat until | `wait until touching("mouse")` · `repeat until x > 10 { }` |
| stop all / this script / other scripts in sprite | `stop all` · `stop this script` · `stop other scripts in sprite` |
| when I start as a clone / create clone / delete this clone | `when I start as a clone { }` · `create clone of myself` · `create clone of "Cat"` · `delete this clone` |

**Sensing**
| Block | EZ code |
|---|---|
| touching (mouse, edge, sprite) | `touching("mouse")` · `touching("edge")` · `touching("Cat")` |
| touching color / color is touching color | `touching_color("red")` · `color_touching("red", "blue")` |
| distance to | `distance_to("mouse")` · `distance_to("Cat")` |
| ask and wait / answer | `name = ask "What's your name?"` · `answer` |
| key pressed / mouse down / mouse x / mouse y | `key_pressed("space")` · `mouse_down()` · `mouse_x` · `mouse_y` |
| set drag mode | `set drag mode "draggable"` (then drag the sprite while the program runs) |
| loudness / timer / reset timer | `loudness` (asks to use the microphone) · `timer` · `reset timer` |
| (property) of (sprite) | `x_of("Cat")` · `y_of` · `direction_of` · `costume_number_of` · `costume_name_of` · `size_of` · `volume_of` · `variable_of("score", "Cat")` |
| current (year...) / days since 2000 / username | `current("hour")` · `days_since_2000()` · `username()` |

**Operators**: `+ - * /`, `random 1 to 10`, `> < ==`, `and or not`, `join("apple", "banana")`, `letter_of(1, "apple")`, `length("apple")`, `"apple" contains "a"`, `7 % 3`, `round(x)`, and `abs floor ceiling sqrt sin cos tan asin acos atan ln log exp`, plus `10 ^ x`.

**Variables and lists**
| Block | EZ code |
|---|---|
| set / change variable | `score = 0` · `score += 1` |
| show / hide variable, show / hide list | `show variable score` · `hide variable score` · `show list my_list` · `hide list my_list` |
| add to / delete / delete all / insert / replace | `add "x" to my_list` · `delete 1 of my_list` · `delete all of my_list` · `insert "x" at 1 of my_list` · `my_list[1] = "x"` |
| item / item # of / length / contains | `my_list[1]` · `position_of("x", my_list)` · `length(my_list)` · `my_list contains "x"` |

**My Blocks**: `define greet(name) { ... }` and `greet("Ana")`. "Run without screen refresh" is `define fast draw_square(size) { ... }`.

**Pen**: `erase all` · `stamp` · `pen down` · `pen up` · `pen color "red"` · `change pen color by 10` · `set pen brightness to 50` (also saturation and transparency) · `change pen size by 1` · `pen size 5`

**Music**: `play drum 1 for 0.25 beats` (drums 1 to 18) · `rest for 0.25 beats` · `play note 60 for 0.5 beats` (60 is middle C) · `set instrument to 1` (instruments 1 to 21) · `set tempo to 60` · `change tempo by 20` · `tempo`

**Text to speech**: `speak "Hello!"` · `set voice to "tenor"` (alto, tenor, squeak, giant, kitten) · `set language to "Spanish"`

Not included: Scratch's extensions that need extra things: video sensing (a camera), translate (an internet service), and hardware like micro:bit or LEGO.

### More about how it runs

- A loop that moves a sprite runs one round per frame (30 a second), so you can watch it move.
- `when` blocks go at the top of a sprite's code. A sprite can have many scripts running at once.
- Clones are copies of a sprite with their own variables. They hear broadcasts and clicks too, just like in Scratch.
- If a program has `when key pressed` or `when clicked` blocks, it keeps listening after its other scripts finish, until you press Stop.
- Emoji costumes turn with the sprite's direction, like Scratch. Use `set rotation style "left-right"` to only flip them.
- Click the stage first so it hears your keys.

## Running in the terminal

You can also run any program without the studio (turtle commands need the studio). In a terminal in this folder:

```powershell
python ez.py examples\hello.ez
```

Or use the launcher:

```powershell
.\ez examples\hello.ez
```

Run `python ez.py` with no file to get **interactive mode**: type a line, press Enter, and it runs right away.

To write your own program, make a file ending in `.ez` (for example `my_game.ez`) and run it the same way.

## Cheat sheet

### Showing things
| Code | What it does |
|---|---|
| `say "Hello!"` | shows Hello! |
| `say x` | shows what's in x |
| `say "Score: {score}"` | puts the value of `score` inside the text |
| `say "a", "b", 3` | shows `a b 3` |

### Variables
| Code | What it does |
|---|---|
| `x = 5` | x is now 5 |
| `x += 10` | x goes up by 10 |
| `x -= 10` | x goes down by 10 |
| `x *= 2` | x is doubled |
| `x /= 2` | x is halved |
| `x++` / `x--` | x goes up / down by 1 |
| `add 5 to score` | same as `score += 5` |
| `remove 5 from score` | same as `score -= 5` |

### Loops
| Code | What it does |
|---|---|
| `forever { ... }` | runs the code again and again (Ctrl+C stops it) |
| `repeat 5 times { ... }` | runs the code 5 times (`times` is optional) |
| `while x < 10 { ... }` | keeps going while x is less than 10 |
| `repeat until x > 10 { ... }` | keeps going until x is more than 10 |
| `for i from 1 to 10 { ... }` | counts 1, 2, 3 ... 10 |
| `for i from 10 to 1 { ... }` | counts down 10, 9, 8 ... 1 |
| `for i from 0 to 100 step 5 { ... }` | counts by 5s |
| `for each item in my_list { ... }` | goes through every item |
| `stop` | leaves the loop right now |
| `skip` | jumps to the next round of the loop |

### Decisions
```
if score > 100 {
    say "You win!"
} else if score > 50 {
    say "Almost!"
} else {
    say "Keep trying"
}
```

| Compare | Also works in words |
|---|---|
| `x == 5` | `x is 5` |
| `x != 5` | `x is not 5` |
| `x > 5` | `x is more than 5` |
| `x < 5` | `x is less than 5` |
| `x >= 5` | `x is at least 5` |
| `x <= 5` | `x is at most 5` |

Combine them with `and`, `or`, `not`: `if age > 12 and age < 20 { ... }`

### Lists
EZ counts from **1**, so `[1]` is the first item and `[-1]` is the last.

```
fruits = ["apple", "banana"]
add "cherry" to fruits
remove "apple" from fruits
say fruits[1]                    # banana
say length(fruits)               # 2
if fruits contains "cherry" { say "yum" }
```

### Functions
```
define greet(name) {
    say "Hi, {name}!"
}
greet("Ana")

define double(n) {
    return n * 2
}
say double(21)                   # 42
```
A function can change variables from outside it, like `score += 1`.

### Other built-in commands
| Code | What it does |
|---|---|
| `wait 1` or `wait 0.5 seconds` | pauses |
| `name = ask "What's your name?"` | asks a question and stores the answer (numbers come back as numbers) |
| `random 1 to 6` | a random whole number from 1 to 6 |
| `random from my_list` | a random item from the list |
| `clear` | clears the screen |
| `quit` | ends the program |
| `# note` or `// note` | a comment; EZ ignores it |

### Built-in functions
`length(x)`, `round(x)`, `round(x, 2)`, `abs(x)`, `sqrt(x)`, `number("42")`, `text(42)`, `is_number(x)`, `upper(t)`, `lower(t)`, `min(...)`, `max(...)`, `join(list, ", ")`, `split(text, ",")`

### Values
- Numbers: `5`, `3.14`, `-2`
- Text: `"hello"` or `'hello'`. `{name}` inside text gets filled in. To show a real curly brace, write `\{`.
- `true`, `false`, `nothing`
- Lists: `[1, 2, 3]`
- Text plus anything joins them: `"Level " + 2` gives `"Level 2"`. Text times a number repeats it: `"ha" * 3` gives `"hahaha"`.

## Friendly errors

When something goes wrong, EZ tells you the line and suggests a fix:

```
Oops! Problem on line 3:
    sya "hi"
  I didn't expect some text here. Did you mean 'say'?
```

## Examples

| File | Shows |
|---|---|
| `examples/hello.ez` | say, variables, text with `{ }` |
| `examples/changing.ez` | `+=`, `-=`, `*=`, `/=`, `++`, `--`, add/remove |
| `examples/forever.ez` | `forever`, `if`, `stop`, `wait` |
| `examples/countdown.ez` | `for`, `repeat`, text tricks |
| `examples/guess.ez` | a guessing game with `ask` and `random` |
| `examples/functions_and_lists.ez` | `define`, `return`, lists |
| `examples/star.ez` | drawing with the turtle (studio) |
| `examples/spiral.ez` | a rainbow spiral (studio) |
| `examples/bounce.ez` | a bouncing ball you steer with arrow keys (studio) |
| `examples/sketch.ez` | draw with the arrow keys (studio) |
| `examples/chase.ez` | two sprites: steer a cat to catch a mouse, with a shared score (studio) |
| `examples/stars.ez` | click to make spinning stars, press space for drums: events, clones, sound (studio) |

## How it works

All of EZ lives in `ez.py`, in three parts:
1. **Tokenizer**: chops your code into words, numbers, text and symbols.
2. **Parser**: arranges those pieces into a tree of instructions.
3. **Interpreter**: walks the tree and does what each instruction says.

To add a new command, add its word to `STATEMENT_WORDS`, teach `parse_statement_body` how to read it, and write an `exec_<name>` method that runs it.

EZ Studio is two more files:
- `studio.py` is a tiny web server that only this computer can reach. It runs every sprite's code with `ez.py` at the same time (each sprite gets its own thread), keeps track of where the sprites are, and streams what happens to the page.
- `studio.html` is the page: the block palette, the block and code editors, and the stage. The `SPECS` list near the top of its script defines every block (what it shows and what code it becomes), so a new command can get a block there too.
