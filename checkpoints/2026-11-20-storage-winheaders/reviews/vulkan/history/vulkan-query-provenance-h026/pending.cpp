
#include <optional>
#include <concepts>
#include <string>
#include <utility>
#include <cassert>
enum HasDefaultValue
{
    WithDefault,
    NoDefault,
    SoftDefault // Change always gets saved to the config
};

template <class T, HasDefaultValue defaultState = WithDefault> class CustomOptional : public std::optional<T>
{
  private:
    T _defaultValue;
    std::optional<T> _configIni;
    bool _volatile;

  public:
    CustomOptional(T defaultValue)
        requires(defaultState != NoDefault)
        : std::optional<T>(), _defaultValue(std::move(defaultValue)), _configIni(std::nullopt), _volatile(false)
    {
    }

    CustomOptional()
        requires(defaultState == NoDefault)
        : std::optional<T>(), _defaultValue(T {}), _configIni(std::nullopt), _volatile(false)
    {
    }

    // Prevents a change from being saved to ini
    constexpr void set_volatile_value(const T& value)
    {
        if (!_volatile)
        { // make sure the previously set value is saved
            if (this->has_value())
                _configIni = this->value();
            else
                _configIni = std::nullopt;
        }
        _volatile = true;
        std::optional<T>::operator=(value);
    }

    constexpr bool has_volatile_value() const noexcept { return _volatile; }

    // Persist a next-launch preference without changing the running pipeline.
    constexpr void queue_for_restart(const T& value)
        requires(defaultState != NoDefault)
    {
        const T running = value_or_default();
        *this = value;
        set_volatile_value(running);
    }

    // Use this when first setting a CustomOptional
    constexpr void set_from_config(const std::optional<T>& opt)
    {
        if (!this->has_value())
        {
            _configIni = opt;
            std::optional<T>::operator=(opt);
        }
    }

    constexpr CustomOptional& operator=(const T& value)
    {
        _volatile = false;
        std::optional<T>::operator=(value);
        return *this;
    }

    constexpr CustomOptional& operator=(T&& value)
    {
        _volatile = false;
        std::optional<T>::operator=(std::move(value));
        return *this;
    }

    constexpr CustomOptional& operator=(const std::optional<T>& opt)
    {
        _volatile = false;
        std::optional<T>::operator=(opt);
        return *this;
    }

    constexpr CustomOptional& operator=(std::optional<T>&& opt)
    {
        _volatile = false;
        std::optional<T>::operator=(std::move(opt));
        return *this;
    }

    // Needed for string literals for some reason
    constexpr CustomOptional& operator=(const char* value)
        requires std::same_as<T, std::string>
    {
        _volatile = false;
        std::optional<T>::operator=(T(value));
        return *this;
    }

    constexpr T value_or_default() const&
        requires(defaultState != NoDefault)
    {
        return this->has_value() ? this->value() : _defaultValue;
    }

    constexpr T value_or_default() &&
        requires(defaultState != NoDefault)
    {
        return this->has_value() ? std::move(this->value()) : std::move(_defaultValue);
    }

    constexpr std::optional<T> value_for_config()
        requires(defaultState == WithDefault)
    {
        if (_volatile)
        {
            if (_configIni != _defaultValue)
                return _configIni;

            return std::nullopt;
        }

        if (!this->has_value() || *this == _defaultValue)
            return std::nullopt;

        return this->value();
    }

    // For a key a game quirk may change: what the player set is written even when it is the default, so a quirk
    // that acts only on auto does not undo it; a quirk's own value, or none, is written as auto.
    constexpr std::optional<T> value_as_chosen()
    {
        if (_volatile)
            return _configIni;

        return *this;
    }

    constexpr std::optional<T> value_for_config()
        requires(defaultState != WithDefault)
    {
        if (_volatile)
            return _configIni;

        if (this->has_value())
            return this->value();

        return std::nullopt;
    }

    constexpr T value_for_config_or(T other)
    {
        auto option = value_for_config();

        if (option.has_value())
            return option.value();
        else
            return other;
    }

    // Like value_for_config(), but keeps an explicit value that happens to equal
    // the class default - "unset" stays a distinct state.
    constexpr std::optional<T> value_for_config_ignore_default()
        requires(defaultState == WithDefault)
    {
        if (_volatile)
            return _configIni;

        if (this->has_value())
            return this->value();

        return std::nullopt;
    }
};


int main() {
 for (bool running : {false,true}) {
  CustomOptional<bool> value(false);
  value=running;
  value.queue_for_restart(!running);
  assert(value.value_or_default()==running);
  assert(value.value_as_chosen()==!running);
  assert(value.value_for_config().value_or(false)==!running);
  value.queue_for_restart(running);
  assert(value.value_or_default()==running);
  assert(value.value_as_chosen()==running);
 }
 CustomOptional<bool> startup(false);
 startup.set_from_config(false);
 startup.set_volatile_value(true);
 startup.queue_for_restart(false);
 assert(startup.value_or_default());
 assert(!startup.value_as_chosen().value());
 CustomOptional<std::string> route("auto");
 route="present";
 route.queue_for_restart("dlssg");
 assert(route.value_or_default()=="present");
 assert(route.value_for_config()=="dlssg");
}
